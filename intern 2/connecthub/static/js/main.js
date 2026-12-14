document.addEventListener('DOMContentLoaded', () => {
    const getCookie = (name) => {
        const value = `; ${document.cookie}`;
        const parts = value.split(`; ${name}=`);
        if (parts.length === 2) return parts.pop().split(';').shift();
        return '';
    };

    const csrfToken = () => getCookie('csrftoken');

    /* ---------- Toast Notifications ---------- */
    const toastContainer = document.getElementById('toast-container');

    const showToast = (message, type = 'info') => {
        if (!toastContainer) return;
        const toast = document.createElement('div');
        toast.className = `toast toast-${type}`;
        toast.innerHTML = `<span></span><button type="button" class="toast-close" aria-label="Close">&times;</button>`;
        toast.querySelector('span').textContent = message;
        toast.querySelector('.toast-close').addEventListener('click', () => toast.remove());
        toastContainer.appendChild(toast);
        setTimeout(() => toast.remove(), 4000);
    };

    document.querySelectorAll('.toast[data-auto-dismiss="true"]').forEach((toast) => {
        const closeBtn = toast.querySelector('.toast-close');
        if (closeBtn) closeBtn.addEventListener('click', () => toast.remove());
        setTimeout(() => toast.remove(), 4000);
    });

    /* ---------- Theme Toggle ---------- */
    document.querySelectorAll('.theme-toggle-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
            const current = document.documentElement.getAttribute('data-theme') || 'dark';
            const next = current === 'dark' ? 'light' : 'dark';
            document.documentElement.setAttribute('data-theme', next);
            localStorage.setItem('connecthub-theme', next);
        });
    });

    /* ---------- Like / Unlike via Fetch API ---------- */
    document.addEventListener('click', async (e) => {
        const btn = e.target.closest('.like-btn');
        if (!btn) return;

        const url = btn.dataset.likeUrl;
        btn.disabled = true;
        try {
            const res = await fetch(url, {
                method: 'POST',
                headers: {
                    'X-CSRFToken': csrfToken(),
                    'X-Requested-With': 'XMLHttpRequest',
                    Accept: 'application/json',
                },
            });
            if (!res.ok) throw new Error('Failed to update like.');
            const data = await res.json();

            btn.classList.toggle('liked', data.liked);
            const svg = btn.querySelector('svg');
            if (svg) svg.setAttribute('fill', data.liked ? 'currentColor' : 'none');
            const countEl = btn.querySelector('.like-count');
            if (countEl) countEl.textContent = data.likes_count;
        } catch (err) {
            showToast(err.message || 'Could not update like.', 'error');
        } finally {
            btn.disabled = false;
        }
    });

    /* ---------- Focus Comment Input ---------- */
    document.addEventListener('click', (e) => {
        const btn = e.target.closest('.comment-focus-btn');
        if (!btn) return;
        const input = document.getElementById(btn.dataset.target);
        if (input) input.focus();
    });

    /* ---------- Add Comment via Fetch API ---------- */
    document.addEventListener('submit', async (e) => {
        const form = e.target.closest('.comment-form');
        if (!form) return;
        e.preventDefault();

        const postId = form.dataset.postId;
        const input = form.querySelector('.comment-input');
        const submitBtn = form.querySelector('button[type="submit"]');
        const content = input.value.trim();
        if (!content) return;

        submitBtn.disabled = true;
        try {
            const res = await fetch(form.action, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfToken(),
                    'X-Requested-With': 'XMLHttpRequest',
                    Accept: 'application/json',
                },
                body: JSON.stringify({ content }),
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.error || 'Could not post comment.');

            const list = document.getElementById(`comments-list-${postId}`);
            if (list) {
                const li = document.createElement('li');
                li.className = 'comment-item';
                li.id = `comment-${data.id}`;

                const avatarLink = document.createElement('a');
                avatarLink.href = data.profile_url;
                avatarLink.className = 'comment-avatar-link';
                const avatarImg = document.createElement('img');
                avatarImg.src = data.avatar_url;
                avatarImg.alt = data.username;
                avatarImg.className = 'avatar avatar-xs';
                avatarLink.appendChild(avatarImg);

                const body = document.createElement('div');
                body.className = 'comment-content';

                const line = document.createElement('div');
                line.className = 'comment-line';
                const authorLink = document.createElement('a');
                authorLink.href = data.profile_url;
                authorLink.className = 'comment-author';
                authorLink.textContent = data.username;

                const textSpan = document.createElement('span');
                textSpan.className = 'comment-text';
                textSpan.textContent = data.content;

                line.appendChild(authorLink);
                line.appendChild(document.createTextNode(' '));
                line.appendChild(textSpan);

                const timeSpan = document.createElement('span');
                timeSpan.className = 'comment-time';
                timeSpan.textContent = data.created_at;

                body.appendChild(line);
                body.appendChild(timeSpan);

                li.appendChild(avatarLink);
                li.appendChild(body);

                if (data.can_delete) {
                    const delBtn = document.createElement('button');
                    delBtn.type = 'button';
                    delBtn.className = 'comment-delete-btn';
                    delBtn.dataset.deleteCommentUrl = data.delete_url;
                    delBtn.dataset.postId = postId;
                    delBtn.title = 'Delete comment';
                    delBtn.setAttribute('aria-label', 'Delete comment');
                    delBtn.innerHTML = '&times;';
                    li.appendChild(delBtn);
                }

                list.appendChild(li);
                list.scrollTop = list.scrollHeight;
            }

            const countEl = document.querySelector(`[data-comment-count-for="${postId}"]`);
            if (countEl) countEl.textContent = data.comments_count;
            input.value = '';
        } catch (err) {
            showToast(err.message || 'Could not post comment.', 'error');
        } finally {
            submitBtn.disabled = false;
        }
    });

    /* ---------- Delete Comment via Fetch API ---------- */
    document.addEventListener('click', async (e) => {
        const btn = e.target.closest('.comment-delete-btn');
        if (!btn) return;

        const url = btn.dataset.deleteCommentUrl;
        const postId = btn.dataset.postId;
        btn.disabled = true;

        try {
            const res = await fetch(url, {
                method: 'POST',
                headers: {
                    'X-CSRFToken': csrfToken(),
                    'X-Requested-With': 'XMLHttpRequest',
                    Accept: 'application/json',
                },
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.error || 'Could not delete comment.');

            const item = btn.closest('.comment-item');
            if (item) item.remove();

            const countEl = document.querySelector(`[data-comment-count-for="${postId}"]`);
            if (countEl) countEl.textContent = data.comments_count;
            showToast('Comment deleted.', 'info');
        } catch (err) {
            showToast(err.message || 'Could not delete comment.', 'error');
            btn.disabled = false;
        }
    });

    /* ---------- Follow / Unfollow via Fetch API ---------- */
    document.addEventListener('click', async (e) => {
        const btn = e.target.closest('.follow-btn');
        if (!btn) return;

        const url = btn.dataset.followUrl;
        const username = btn.dataset.username;
        const counterId = btn.dataset.followersCounter;

        btn.disabled = true;
        try {
            const res = await fetch(url, {
                method: 'POST',
                headers: {
                    'X-CSRFToken': csrfToken(),
                    'X-Requested-With': 'XMLHttpRequest',
                    Accept: 'application/json',
                },
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.error || 'Could not update follow status.');

            document.querySelectorAll(`.follow-btn[data-username="${CSS.escape(username)}"]`).forEach((el) => {
                el.textContent = data.following ? 'Following' : 'Follow';
                el.classList.toggle('following', data.following);
                el.classList.toggle('btn-secondary', data.following);
                el.classList.toggle('btn-primary', !data.following);
            });

            if (counterId) {
                const counterEl = document.getElementById(counterId);
                if (counterEl) counterEl.textContent = data.followers_count;
            }
            showToast(data.following ? `Following @${username}` : `Unfollowed @${username}`, 'success');
        } catch (err) {
            showToast(err.message || 'Could not update follow status.', 'error');
        } finally {
            btn.disabled = false;
        }
    });

    /* ---------- Confirm Post Deletion ---------- */
    document.addEventListener('submit', (e) => {
        const form = e.target.closest('.delete-post-form');
        if (!form) return;
        if (!window.confirm('Are you sure you want to delete this post?')) {
            e.preventDefault();
        }
    });

    /* ---------- Live Image Preview (Create Post & Edit Profile) ---------- */
    const postImageInput = document.getElementById('id_image');
    const postPreviewImg = document.getElementById('post-image-preview');
    const postPlaceholder = document.getElementById('post-preview-placeholder');

    if (postImageInput && postPreviewImg) {
        postImageInput.addEventListener('change', () => {
            const file = postImageInput.files[0];
            if (!file) return;
            const reader = new FileReader();
            reader.onload = (ev) => {
                postPreviewImg.src = ev.target.result;
                postPreviewImg.hidden = false;
                if (postPlaceholder) postPlaceholder.hidden = true;
            };
            reader.readAsDataURL(file);
        });
    }

    const avatarInput = document.getElementById('id_profile_picture');
    const avatarPreview = document.getElementById('avatar-preview');
    if (avatarInput && avatarPreview) {
        avatarInput.addEventListener('change', () => {
            const file = avatarInput.files[0];
            if (!file) return;
            const reader = new FileReader();
            reader.onload = (ev) => {
                avatarPreview.src = ev.target.result;
            };
            reader.readAsDataURL(file);
        });
    }
});
