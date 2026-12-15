import datetime

from CTFd.models import Challenges, db
from CTFd.plugins.challenge_discussion import (
    WriteupReview,
    WriteupRevision,
    WriteupRubricCriterion,
    WriteupSubmission,
)
from tests.helpers import (
    create_ctfd,
    destroy_ctfd,
    gen_challenge,
    gen_solve,
    gen_user,
    login_as_user,
)


def test_reviewed_writeup_can_be_resubmitted_with_feedback_history():
    app = create_ctfd(enable_plugins=True)
    with app.app_context():
        user = gen_user(app.db, name="writer")
        challenge = gen_challenge(app.db)
        gen_solve(app.db, user_id=user.id, challenge_id=challenge.id)

        criterion = WriteupRubricCriterion(name="Clarity", max_score=10)
        submission = WriteupSubmission(
            challenge_id=challenge.id,
            user_id=user.id,
            content="Original explanation",
            status="reviewed",
        )
        db.session.add_all([criterion, submission])
        db.session.flush()
        db.session.add(
            WriteupReview(
                submission_id=submission.id,
                reviewer_id=1,
                scores={str(criterion.id): 7},
                comment="Explain the final step.",
                total_score=7,
                max_score=10,
            )
        )
        db.session.commit()
        challenge_id = challenge.id
        submission_id = submission.id

        client = login_as_user(app, name="writer")
        response = client.post(
            "/api/v1/discussion/writeups",
            json={
                "challenge_id": challenge_id,
                "content": "Revised explanation with the final step.",
            },
        )

        assert response.status_code == 200
        data = response.get_json()["data"]
        assert data["status"] == "draft"
        assert data["review"] is None
        assert len(data["previous_versions"]) == 1
        assert data["previous_versions"][0]["content"] == "Original explanation"
        assert data["previous_versions"][0]["review"]["comment"] == "Explain the final step."

        assert WriteupRevision.query.filter_by(submission_id=submission_id).count() == 1
        assert WriteupReview.query.filter_by(submission_id=submission_id).first() is None
        assert WriteupSubmission.query.get(submission_id).content == "Revised explanation with the final step."

    destroy_ctfd(app)


def test_plugin_urls_include_application_root():
    app = create_ctfd(enable_plugins=True, application_root="/ctf")
    with app.app_context():
        user = gen_user(app.db, name="writer")
        challenge = gen_challenge(app.db)
        gen_solve(app.db, user_id=user.id, challenge_id=challenge.id)
        challenge_id = challenge.id

        client = login_as_user(app, name="writer")
        response = client.get(
            f"/challenges/{challenge_id}/discuss/general"
        )

        assert response.status_code == 200
        html = response.get_data(as_text=True)
        assert 'href="../../../challenges"' in html
        assert (
            'src="../../../plugins/challenge_discussion/assets/vendor/purify.min.js"'
            in html
        )
        assert 'var DISCUSSION_API_ROOT = "../../../api/v1/discussion";' in html
        assert (
            'src="/ctf/plugins/challenge_discussion/assets/js/discussion.js"'
            in html
        )

        response = client.get(
            f"/challenges/{challenge_id}/discuss/writeup"
        )
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        assert (
            'src="../../../plugins/challenge_discussion/assets/js/writeup.js"'
            in html
        )

    destroy_ctfd(app)


def test_challenge_api_persists_page_toggles_and_writeup_deadline():
    app = create_ctfd(enable_plugins=True)
    with app.app_context():
        client = login_as_user(app, name="admin")
        create_form = client.get("/api/v1/challenges/types").get_json()["data"][
            "standard"
        ]["create"]
        assert 'name="general_discussion_enabled"' in create_form
        assert 'name="post_solve_discussion_enabled"' in create_form
        assert 'name="writeup_enabled"' in create_form
        assert 'name="writeup_deadline"' in create_form

        response = client.post(
            "/api/v1/challenges",
            json={
                "name": "Configured challenge",
                "category": "web",
                "description": "description",
                "value": 100,
                "state": "visible",
                "type": "standard",
                "general_discussion_enabled": False,
                "post_solve_discussion_enabled": True,
                "writeup_enabled": False,
                "writeup_deadline": "2030-01-02T03:04:00Z",
            },
        )

        assert response.status_code == 200
        data = response.get_json()["data"]
        assert data["discussion_enabled"] is False
        assert data["general_discussion_enabled"] is False
        assert data["post_solve_discussion_enabled"] is True
        assert data["writeup_enabled"] is False
        assert data["writeup_deadline"] == "2030-01-02T03:04:00Z"

        challenge = Challenges.query.get(data["id"])
        assert challenge.general_discussion_enabled is False
        assert challenge.post_solve_discussion_enabled is True
        assert challenge.writeup_enabled is False
        assert challenge.writeup_deadline == datetime.datetime(2030, 1, 2, 3, 4)

        update_page = client.get(f"/admin/challenges/{challenge.id}")
        assert update_page.status_code == 200
        update_html = update_page.get_data(as_text=True)
        assert 'name="general_discussion_enabled"' in update_html
        assert 'name="post_solve_discussion_enabled"' in update_html
        assert 'name="writeup_enabled"' in update_html
        assert 'name="writeup_deadline"' in update_html

        response = client.patch(
            f"/api/v1/challenges/{challenge.id}",
            json={
                "general_discussion_enabled": True,
                "post_solve_discussion_enabled": False,
                "writeup_enabled": True,
                "writeup_deadline": None,
            },
        )
        assert response.status_code == 200
        data = response.get_json()["data"]
        assert data["discussion_enabled"] is False
        assert data["general_discussion_enabled"] is True
        assert data["post_solve_discussion_enabled"] is False
        assert data["writeup_enabled"] is True
        assert data["writeup_deadline"] is None

    destroy_ctfd(app)


def test_blank_writeup_deadline_publishes_with_unlimited_editing():
    app = create_ctfd(enable_plugins=True)
    with app.app_context():
        admin = login_as_user(app, name="admin")
        response = admin.post(
            "/api/v1/challenges",
            json={
                "name": "Unlimited writeups",
                "category": "web",
                "description": "description",
                "value": 100,
                "state": "visible",
                "type": "standard",
                "writeup_deadline": "",
            },
        )
        assert response.status_code == 200
        data = response.get_json()["data"]
        assert data["state"] == "visible"
        assert data["writeup_deadline"] is None
        assert Challenges.query.get(data["id"]).writeup_deadline is None

    destroy_ctfd(app)


def test_page_toggles_are_independent_and_admins_are_exempt():
    app = create_ctfd(enable_plugins=True)
    with app.app_context():
        user = gen_user(app.db, name="solver")
        challenge = gen_challenge(
            app.db,
            general_discussion_enabled=False,
            post_solve_discussion_enabled=True,
            writeup_enabled=False,
        )
        gen_solve(app.db, user_id=user.id, challenge_id=challenge.id)
        challenge_id = challenge.id

        client = login_as_user(app, name="solver")
        assert client.get(
            f"/challenges/{challenge_id}/discuss/general"
        ).status_code == 403
        assert client.get(
            f"/challenges/{challenge_id}/discuss/spoiler"
        ).status_code == 200
        assert client.get(
            f"/challenges/{challenge_id}/discuss/writeup"
        ).status_code == 403

        response = client.get(
            f"/api/v1/discussion/posts?challenge_id={challenge_id}&type=general"
        )
        assert response.status_code == 403
        response = client.post(
            "/api/v1/discussion/posts",
            json={
                "challenge_id": challenge_id,
                "post_type": "general",
                "content": "Bypass attempt",
            },
        )
        assert response.status_code == 403
        response = client.post(
            "/api/v1/discussion/posts",
            json={
                "challenge_id": challenge_id,
                "post_type": "spoiler",
                "content": "Enabled post-solve page",
            },
        )
        assert response.status_code == 200
        response = client.get(
            f"/api/v1/discussion/writeups?challenge_id={challenge_id}"
        )
        assert response.status_code == 403
        response = client.post(
            "/api/v1/discussion/writeups",
            json={"challenge_id": challenge_id, "content": "Bypass attempt"},
        )
        assert response.status_code == 403

        admin = login_as_user(app, name="admin")
        for suffix in ("general", "spoiler", "writeup"):
            response = admin.get(f"/challenges/{challenge_id}/discuss/{suffix}")
            assert response.status_code == 200
        response = admin.post(
            "/api/v1/discussion/posts",
            json={
                "challenge_id": challenge_id,
                "post_type": "general",
                "content": "Admin post",
            },
        )
        assert response.status_code == 200

    destroy_ctfd(app)


def test_writeup_deadline_blocks_students_but_keeps_writeups_readable():
    app = create_ctfd(enable_plugins=True)
    with app.app_context():
        user = gen_user(app.db, name="deadline-writer")
        challenge = gen_challenge(
            app.db,
            writeup_deadline=datetime.datetime.utcnow() + datetime.timedelta(days=1),
        )
        gen_solve(app.db, user_id=user.id, challenge_id=challenge.id)
        challenge_id = challenge.id
        client = login_as_user(app, name="deadline-writer")

        response = client.post(
            "/api/v1/discussion/writeups",
            json={"challenge_id": challenge_id, "content": "Before deadline"},
        )
        assert response.status_code == 200

        # Reproduce an admin changing an already-published deadline to the past.
        admin = login_as_user(app, name="admin")
        response = admin.patch(
            f"/api/v1/challenges/{challenge_id}",
            json={"writeup_deadline": "2000-01-01T00:00:00Z"},
        )
        assert response.status_code == 200
        assert response.get_json()["data"]["writeup_deadline"] == (
            "2000-01-01T00:00:00Z"
        )
        assert Challenges.query.get(challenge_id).writeup_deadline == datetime.datetime(
            2000, 1, 1
        )

        response = client.post(
            "/api/v1/discussion/writeups",
            json={"challenge_id": challenge_id, "content": "After deadline"},
        )
        assert response.status_code == 403
        assert response.get_json()["errors"] == "The writeup editing deadline has passed."

        response = client.get(f"/challenges/{challenge_id}/discuss/writeup")
        assert response.status_code == 200
        assert "Writeup editing is closed." in response.get_data(as_text=True)
        response = client.get(
            f"/api/v1/discussion/writeups/my?challenge_id={challenge_id}"
        )
        assert response.status_code == 200
        assert response.get_json()["data"]["content"] == "Before deadline"

        # Admins are exempt from both the solve gate and the deadline.
        response = admin.post(
            "/api/v1/discussion/writeups",
            json={"challenge_id": challenge_id, "content": "Admin writeup"},
        )
        assert response.status_code == 200

    destroy_ctfd(app)
