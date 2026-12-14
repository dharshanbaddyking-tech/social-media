import io
import shutil
import tempfile

from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Comment, Follow, Like, Post, User

TEMP_MEDIA_ROOT = tempfile.mkdtemp()


def make_test_image(name='test.png'):
    buf = io.BytesIO()
    img = Image.new('RGB', (40, 40), color=(99, 102, 241))
    img.save(buf, format='PNG')
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type='image/png')


@override_settings(MEDIA_ROOT=TEMP_MEDIA_ROOT)
class ConnectHubTestSuite(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEMP_MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.alice = User.objects.create_user(
            username='alice',
            email='alice@example.com',
            password='StrongPassword123!',
            first_name='Alice',
            last_name='Smith',
        )
        self.bob = User.objects.create_user(
            username='bob',
            email='bob@example.com',
            password='StrongPassword123!',
        )

    def test_auth_required_and_login_logout(self):
        res = self.client.get(reverse('home'))
        self.assertEqual(res.status_code, 302)
        self.assertIn(reverse('login'), res.url)

        login_res = self.client.post(
            reverse('login'),
            {'username': 'alice', 'password': 'StrongPassword123!'},
        )
        self.assertRedirects(login_res, reverse('home'))

        logout_res = self.client.post(reverse('logout'))
        self.assertRedirects(logout_res, reverse('login'))

    def test_registration_and_duplicate_prevention(self):
        res = self.client.post(
            reverse('register'),
            {
                'username': 'charlie',
                'email': 'charlie@example.com',
                'password1': 'AnotherStrong99!',
                'password2': 'AnotherStrong99!',
                'profile_picture': make_test_image('avatar.png'),
            },
        )
        self.assertRedirects(res, reverse('home'))
        self.assertTrue(User.objects.filter(username='charlie').exists())

        self.client.logout()
        dup_res = self.client.post(
            reverse('register'),
            {
                'username': 'alice',
                'email': 'new@example.com',
                'password1': 'AnotherStrong99!',
                'password2': 'AnotherStrong99!',
            },
        )
        self.assertEqual(dup_res.status_code, 200)
        self.assertFormError(dup_res.context['form'], 'username', 'A user with that username already exists.')

    def test_profile_edit_and_post_crud_permissions(self):
        self.client.force_login(self.alice)

        edit_res = self.client.post(
            reverse('edit_profile'),
            {
                'first_name': 'Alice',
                'last_name': 'Updated',
                'email': 'alice@example.com',
                'bio': 'Photography enthusiast',
            },
        )
        self.assertRedirects(edit_res, reverse('profile', args=['alice']))
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.bio, 'Photography enthusiast')

        create_res = self.client.post(
            reverse('create_post'),
            {'image': make_test_image('post.png'), 'caption': 'Sunset vibes'},
        )
        self.assertRedirects(create_res, reverse('home'))
        post = Post.objects.get(user=self.alice)
        self.assertEqual(post.caption, 'Sunset vibes')

        feed_res = self.client.get(reverse('home'))
        self.assertContains(feed_res, 'Sunset vibes')

        # Bob cannot edit or delete Alice's post
        self.client.force_login(self.bob)
        self.assertEqual(self.client.get(reverse('edit_post', args=[post.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('delete_post', args=[post.pk])).status_code, 403)

        # Alice can edit & delete her own post
        self.client.force_login(self.alice)
        self.client.post(reverse('edit_post', args=[post.pk]), {'caption': 'Updated vibes'})
        post.refresh_from_db()
        self.assertEqual(post.caption, 'Updated vibes')

        self.client.post(reverse('delete_post', args=[post.pk]))
        self.assertFalse(Post.objects.filter(pk=post.pk).exists())

    def test_like_comment_follow_and_search(self):
        post = Post.objects.create(
            user=self.alice,
            image=make_test_image('feed.png'),
            caption='Hello ConnectHub',
        )
        self.client.force_login(self.bob)

        # Like & unlike via AJAX
        like_url = reverse('toggle_like', args=[post.pk])
        res1 = self.client.post(like_url, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(res1.json(), {'liked': True, 'likes_count': 1})
        self.assertTrue(Like.objects.filter(user=self.bob, post=post).exists())

        res2 = self.client.post(like_url, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(res2.json(), {'liked': False, 'likes_count': 0})

        # Add & delete comment via AJAX + permission check
        comment_res = self.client.post(
            reverse('add_comment', args=[post.pk]),
            {'content': 'Awesome shot!'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(comment_res.status_code, 201)
        comment_id = comment_res.json()['id']

        # Alice cannot delete Bob's comment
        self.client.force_login(self.alice)
        forbidden_del = self.client.post(
            reverse('delete_comment', args=[comment_id]),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(forbidden_del.status_code, 403)

        # Bob deletes his own comment
        self.client.force_login(self.bob)
        ok_del = self.client.post(
            reverse('delete_comment', args=[comment_id]),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(ok_del.status_code, 200)
        self.assertFalse(Comment.objects.filter(pk=comment_id).exists())

        # Follow & unfollow + self-follow prevention
        self_follow = self.client.post(
            reverse('toggle_follow', args=['bob']),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(self_follow.status_code, 400)

        follow_res = self.client.post(
            reverse('toggle_follow', args=['alice']),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(follow_res.json()['following'], True)
        self.assertEqual(follow_res.json()['followers_count'], 1)
        self.assertTrue(Follow.objects.filter(follower=self.bob, following=self.alice).exists())

        # Search
        search_res = self.client.get(reverse('search'), {'q': 'ali'})
        self.assertContains(search_res, 'alice')
