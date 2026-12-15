/**
 * writeup.js
 *
 * Handles the student writeup page (/challenges/<id>/discuss/writeup).
 *
 * Expects these globals to be set by the template before this script loads:
 *   CHALLENGE_ID, CURRENT_USER_ID, IS_ADMIN, CSRF_TOKEN
 */
(function () {
  "use strict";

  // -------------------------------------------------------------------------
  // Utilities
  // -------------------------------------------------------------------------

  function renderMarkdown(text) {
    if (window.marked && window.hljs) {
      // Set marked options with syntax highlighting
      marked.setOptions({
        breaks: true,
        gfm: true,
        highlight: function(code, lang) {
          try {
            if (lang) {
              return window.hljs.highlight(code, { language: lang, ignoreIllegals: true }).value;
            }
          } catch (e) {
            // Fallback to auto highlighting
          }
          try {
            return window.hljs.highlightAuto(code).value;
          } catch (e) {
            // Fallback to escaped code
            return code.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
          }
        }
      });
      var html = marked.parse(text || "");
      return window.DOMPurify ? DOMPurify.sanitize(html) : escapeHtml(text || "");
    }
    if (window.marked) {
      var markedHtml = marked.parse(text || "", { breaks: true, gfm: true });
      return window.DOMPurify ? DOMPurify.sanitize(markedHtml) : escapeHtml(text || "");
    }
    return '<span style="white-space:pre-wrap">' + escapeHtml(text || "") + "</span>";
  }

  function escapeHtml(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function htmlFragment(html) {
    if (window.DOMPurify) {
      return DOMPurify.sanitize(html, { RETURN_DOM_FRAGMENT: true });
    }
    return document.createTextNode(String(html || "").replace(/<[^>]*>/g, ""));
  }

  function setSafeHtml(el, html) {
    el.replaceChildren(htmlFragment(html));
  }

  function formatDate(iso) {
    return new Date(iso).toLocaleString();
  }

  function scoreColor(score, max) {
    if (max === 0) return "#6c757d";
    var ratio = score / max;
    if (ratio >= 0.8) return "#198754";
    if (ratio >= 0.5) return "#ffc107";
    return "#dc3545";
  }

  // -------------------------------------------------------------------------
  // Render a score bar for a single criterion
  // -------------------------------------------------------------------------

  function buildScoreBarHtml(name, score, max) {
    var pct = max > 0 ? Math.round((score / max) * 100) : 0;
    var color = scoreColor(score, max);
    return (
      '<div class="mb-2">' +
        '<div class="d-flex justify-content-between mb-1">' +
          '<span class="small fw-semibold">' + escapeHtml(name) + '</span>' +
          '<span class="small fw-bold" style="color:' + color + '">' + score + ' / ' + max + '</span>' +
        '</div>' +
        '<div class="progress" style="height:8px;">' +
          '<div class="progress-bar" role="progressbar"' +
            ' style="width:' + pct + '%;background-color:' + color + ';"' +
            ' aria-valuenow="' + score + '" aria-valuemin="0" aria-valuemax="' + max + '">' +
          '</div>' +
        '</div>' +
      '</div>'
    );
  }

  // -------------------------------------------------------------------------
  // Render the full review block (used for both own and others' writeups)
  // -------------------------------------------------------------------------

  function buildReviewHtml(review) {
    if (!review) return "";

    var scoresHtml = "";
    if (review.scores && review.scores.length) {
      review.scores.forEach(function (s) {
        scoresHtml += buildScoreBarHtml(s.name, s.score, s.max_score);
      });
    }

    var totalColor = scoreColor(review.total_score, review.max_score);
    var commentHtml = review.comment
      ? '<div class="mt-3 pt-2 border-top">' +
          '<p class="mb-1 small text-muted fw-semibold text-uppercase">Teacher Comment</p>' +
          '<div class="mb-0 small">' + renderMarkdown(review.comment) + "</div>" +
        "</div>"
      : "";

    return (
      '<div class="mt-3 p-3 rounded border review-feedback-box">' +
        '<p class="mb-2 small text-muted fw-semibold text-uppercase">' +
          '<i class="fas fa-star text-warning"></i> Teacher Feedback' +
        "</p>" +
        scoresHtml +
        '<div class="d-flex justify-content-between align-items-center mt-2 pt-2 border-top">' +
          '<strong>Total</strong>' +
          '<span class="fs-6 fw-bold" style="color:' + totalColor + '">' +
            review.total_score + " / " + review.max_score +
          "</span>" +
        "</div>" +
        commentHtml +
      "</div>"
    );
  }

  // -------------------------------------------------------------------------
  // Delete a writeup (admin only)
  // -------------------------------------------------------------------------

  function deleteWriteup(submissionId, cardEl) {
    if (!confirm("Delete this writeup and its review permanently?")) return;
    fetch(DISCUSSION_API_ROOT + "/writeups/" + submissionId, {
      method: "DELETE",
      headers: { "Content-Type": "application/json", "CSRF-Token": CSRF_TOKEN },
      body: JSON.stringify({}),
    })
      .then(function (r) {
        if (!r.ok) {
          if (r.status === 401 || r.status === 403) {
            alert("You don't have permission to delete this writeup.");
          } else {
            alert("Delete failed with status " + r.status);
          }
          throw new Error("HTTP " + r.status);
        }
        return r.json();
      })
      .then(function (data) {
        if (data.success) {
          cardEl.remove();
          var badge = document.getElementById("reviewed-count");
          if (badge) badge.textContent = Math.max(0, parseInt(badge.textContent) - 1);
        } else {
          alert(data.errors || "Delete failed");
        }
      })
      .catch(function (err) {
        if (!err.message.startsWith("HTTP")) {
          alert("Network error. Please try again.");
        }
      });
  }

  // -------------------------------------------------------------------------
  // Render the "All reviewed writeups" list
  // -------------------------------------------------------------------------

  function renderAllWriteups(submissions) {
    var container = document.getElementById("all-writeups-list");
    var reviewed = submissions.filter(function (s) {
      return s.status === "reviewed" && s.user_id !== CURRENT_USER_ID;
    });

    document.getElementById("reviewed-count").textContent = reviewed.length;

    if (!reviewed.length) {
      setSafeHtml(container, '<p class="text-muted text-center py-4">No reviewed writeups yet.</p>');
      return;
    }

    setSafeHtml(container, reviewed
      .map(function (sub) {
        var deleteBtn = IS_ADMIN
          ? '<button class="btn btn-sm btn-outline-danger delete-writeup-btn ms-2"' +
              ' data-id="' + sub.id + '">' +
              '<i class="fas fa-trash"></i>' +
            '</button>'
          : "";
        return (
          '<div class="card mb-4" id="writeup-card-' + sub.id + '">' +
            '<div class="card-header d-flex justify-content-between align-items-center">' +
              '<span><i class="fas fa-user me-1"></i><strong>' +
                escapeHtml(sub.username) +
              "</strong></span>" +
              '<div class="d-flex align-items-center gap-1">' +
                '<small class="text-muted">' + formatDate(sub.created_at) + "</small>" +
                deleteBtn +
              "</div>" +
            "</div>" +
            '<div class="card-body">' +
              '<div class="markdown-body mb-3">' + renderMarkdown(sub.content) + "</div>" +
              buildReviewHtml(sub.review) +
            "</div>" +
          "</div>"
        );
      })
      .join(""));

    if (IS_ADMIN) {
      container.querySelectorAll(".delete-writeup-btn").forEach(function (btn) {
        btn.addEventListener("click", function () {
          var card = document.getElementById("writeup-card-" + btn.dataset.id);
          deleteWriteup(parseInt(btn.dataset.id), card);
        });
      });
    }
  }

  // -------------------------------------------------------------------------
  // Render own writeup section
  // -------------------------------------------------------------------------

  var currentSubmission = null;

  function renderRevisionHistory(revisions) {
    var history = document.getElementById("writeup-revision-history");
    var list = document.getElementById("writeup-revision-list");
    if (!revisions || !revisions.length) {
      history.classList.add("d-none");
      list.replaceChildren();
      return;
    }

    history.classList.remove("d-none");
    setSafeHtml(list, revisions.map(function (revision, index) {
      return (
        '<div class="card mb-3">' +
          '<div class="card-header small text-muted">' +
            'Version ' + (revisions.length - index) + ' reviewed ' +
            escapeHtml(formatDate(revision.reviewed_at)) +
          '</div>' +
          '<div class="card-body">' +
            '<div class="markdown-body mb-3">' + renderMarkdown(revision.content) + '</div>' +
            buildReviewHtml(revision.review) +
          '</div>' +
        '</div>'
      );
    }).join(""));
  }

  function renderOwnWriteup(sub) {
    var editor = document.getElementById("writeup-editor");
    var reviewed = document.getElementById("writeup-reviewed");
    var badge = document.getElementById("writeup-status-badge");

    if (!sub) {
      // No writeup yet — show empty editor
      editor.classList.remove("d-none");
      reviewed.classList.add("d-none");
      setSafeHtml(badge, '<span class="badge bg-secondary">Not submitted</span>');
      renderRevisionHistory([]);
      return;
    }

    currentSubmission = sub;
    renderRevisionHistory(sub.previous_versions || []);

    if (sub.status === "reviewed") {
      // Lock editor, show rendered content + review
      editor.classList.add("d-none");
      reviewed.classList.remove("d-none");
      setSafeHtml(badge, '<span class="badge bg-success">Reviewed</span>');

      setSafeHtml(document.getElementById("writeup-content-rendered"), renderMarkdown(sub.content));

      if (sub.review) {
        // Populate per-criterion score bars
        var scoresContainer = document.getElementById("review-criteria-scores");
        scoresContainer.replaceChildren();
        if (sub.review.scores && sub.review.scores.length) {
          sub.review.scores.forEach(function (s) {
            scoresContainer.appendChild(htmlFragment(buildScoreBarHtml(s.name, s.score, s.max_score)));
          });
        }
        // Total
        var totalColor = scoreColor(sub.review.total_score, sub.review.max_score);
        document.getElementById("review-total-score").textContent =
          sub.review.total_score + " / " + sub.review.max_score;
        document.getElementById("review-total-score").style.color = totalColor;
        // Comment
        if (sub.review.comment) {
          document.getElementById("review-comment-block").classList.remove("d-none");
          setSafeHtml(document.getElementById("review-comment-text"), renderMarkdown(sub.review.comment));
        } else {
          document.getElementById("review-comment-block").classList.add("d-none");
        }
      }
    } else {
      // Draft — show editor pre-filled
      editor.classList.remove("d-none");
      reviewed.classList.add("d-none");
      var label = sub.previous_versions && sub.previous_versions.length ? "Resubmitted" : "Draft";
      setSafeHtml(badge, '<span class="badge bg-warning text-dark">' + label + '</span>');
      document.getElementById("writeup-content").value = sub.content;
      document.getElementById("writeup-save-btn").innerHTML =
        '<i class="fas fa-floppy-disk"></i> ' +
        (sub.previous_versions && sub.previous_versions.length ? "Update Resubmission" : "Save Writeup");
    }
  }

  // -------------------------------------------------------------------------
  // Save writeup
  // -------------------------------------------------------------------------

  function lockWriteupEditor(message) {
    WRITEUP_LOCKED = true;
    document.getElementById("writeup-content").disabled = true;
    document.getElementById("writeup-save-btn").disabled = true;
    document.getElementById("revise-writeup-btn").classList.add("d-none");
    document.getElementById("writeup-save-status").textContent = message;
  }

  document.getElementById("writeup-form").addEventListener("submit", function (e) {
    e.preventDefault();
    if (WRITEUP_LOCKED && !IS_ADMIN) return;
    var content = document.getElementById("writeup-content").value.trim();
    if (!content) return;

    var btn = document.getElementById("writeup-save-btn");
    var status = document.getElementById("writeup-save-status");
    btn.disabled = true;
    status.textContent = "Saving…";

    fetch(DISCUSSION_API_ROOT + "/writeups", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "CSRF-Token": CSRF_TOKEN,
      },
      body: JSON.stringify({ challenge_id: CHALLENGE_ID, content: content }),
    })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        btn.disabled = false;
        if (data.success) {
          status.textContent = "Saved " + new Date().toLocaleTimeString();
          renderOwnWriteup(data.data);
        } else {
          status.textContent = "";
          if ((data.errors || "").toLowerCase().indexOf("deadline") !== -1) {
            lockWriteupEditor("Editing deadline passed");
          }
          alert(data.errors || "Save failed");
        }
      })
      .catch(function () {
        btn.disabled = false;
        status.textContent = "";
        alert("Network error. Please try again.");
      });
  });

  document.getElementById("revise-writeup-btn").addEventListener("click", function () {
    if (WRITEUP_LOCKED && !IS_ADMIN) return;
    if (!currentSubmission) return;
    document.getElementById("writeup-content").value = currentSubmission.content;
    document.getElementById("writeup-editor").classList.remove("d-none");
    document.getElementById("writeup-save-btn").innerHTML =
      '<i class="fas fa-paper-plane"></i> Submit Revised Writeup';
    document.getElementById("writeup-content").focus();
  });

  // -------------------------------------------------------------------------
  // Initial page load
  // -------------------------------------------------------------------------

  function loadPage() {
    // Load own writeup
    fetch(DISCUSSION_API_ROOT + "/writeups/my?challenge_id=" + CHALLENGE_ID)
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (data.success) renderOwnWriteup(data.data);
      });

    // Load all writeups for the reviewed list
    fetch(DISCUSSION_API_ROOT + "/writeups?challenge_id=" + CHALLENGE_ID)
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (data.success) renderAllWriteups(data.data);
        else
          setSafeHtml(
            document.getElementById("all-writeups-list"),
            '<div class="alert alert-danger">' + escapeHtml(data.errors) + "</div>"
          );
      });
  }

  loadPage();
})();
