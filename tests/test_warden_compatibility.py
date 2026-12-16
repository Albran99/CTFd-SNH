from CTFd.plugins.challenge_discussion import WriteupSubmission
from CTFd.plugins.warden import blocks
from tests.helpers import (
    create_ctfd,
    destroy_ctfd,
    gen_challenge,
    gen_solve,
    gen_team,
    gen_user,
    login_as_user,
)


def test_warden_and_discussion_plugin_load_and_work_together():
    app = create_ctfd(enable_plugins=True)
    with app.app_context():
        user = gen_user(app.db, name="joint-user")
        challenge = gen_challenge(app.db)
        gen_solve(app.db, user_id=user.id, challenge_id=challenge.id)
        user_id = user.id
        challenge_id = challenge.id

        client = login_as_user(app, name="joint-user")
        assert (
            client.get(f"/challenges/{challenge_id}/discuss/general").status_code == 200
        )
        response = client.post(
            "/api/v1/discussion/writeups",
            json={"challenge_id": challenge_id, "content": "Joint plugin writeup"},
        )
        assert response.status_code == 200
        assert (
            WriteupSubmission.query.filter_by(
                challenge_id=challenge_id, user_id=user_id
            ).count()
            == 1
        )

        admin = login_as_user(app, name="admin")
        assert admin.get("/admin/warden").status_code == 200

    destroy_ctfd(app)


def test_warden_team_block_also_blocks_custom_challenge_routes():
    app = create_ctfd(enable_plugins=True, user_mode="teams")
    with app.app_context():
        team = gen_team(app.db, name="blocked-team", member_count=1)
        user = team.members[0]
        challenge = gen_challenge(app.db)
        gen_solve(
            app.db,
            user_id=user.id,
            team_id=team.id,
            challenge_id=challenge.id,
        )
        username = user.name
        challenge_id = challenge.id
        blocks.add_block(challenge_id, f"t{team.id}")

        client = login_as_user(app, name=username)
        response = client.get(f"/challenges/{challenge_id}/discuss/writeup")
        assert response.status_code == 404
        response = client.get(
            f"/api/v1/discussion/writeups?challenge_id={challenge_id}"
        )
        assert response.status_code == 404

    destroy_ctfd(app)


def test_warden_challenge_block_also_blocks_discussion_and_writeup_routes():
    app = create_ctfd(enable_plugins=True)
    with app.app_context():
        user = gen_user(app.db, name="blocked-user")
        challenge = gen_challenge(app.db)
        gen_solve(app.db, user_id=user.id, challenge_id=challenge.id)
        user_id = user.id
        challenge_id = challenge.id
        challenge_name = challenge.name
        blocks.add_block(challenge_id, f"u{user_id}")

        client = login_as_user(app, name="blocked-user")
        for page in ("general", "spoiler", "writeup"):
            response = client.get(f"/challenges/{challenge_id}/discuss/{page}")
            assert response.status_code == 404

        response = client.get(
            f"/api/v1/discussion/posts?challenge_id={challenge_id}&type=general"
        )
        assert response.status_code == 404
        response = client.post(
            "/api/v1/discussion/writeups",
            json={"challenge_id": challenge_id, "content": "Bypass attempt"},
        )
        assert response.status_code == 404
        response = client.get("/forum")
        assert response.status_code == 200
        assert challenge_name not in response.get_data(as_text=True)
        assert (
            WriteupSubmission.query.filter_by(
                challenge_id=challenge_id, user_id=user_id
            ).count()
            == 0
        )

        # Warden never blocks admins, including on custom plugin routes.
        admin = login_as_user(app, name="admin")
        for page in ("general", "spoiler", "writeup"):
            response = admin.get(f"/challenges/{challenge_id}/discuss/{page}")
            assert response.status_code == 200
        assert challenge_name in admin.get("/forum").get_data(as_text=True)

    destroy_ctfd(app)
