import json

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Count, Exists, OuterRef, Prefetch, Q
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.timesince import timesince
from django.views.decorators.http import require_POST

from .forms import (
    CommentForm,
    EditPostForm,
    EditProfileForm,
    LoginForm,
    PostForm,
    RegisterForm,
)
from .models import Comment, Follow, Like, Post, User


def _is_ajax(request):
    return request.headers.get('X-Requested-With') == 'XMLHttpRequest' or (
        'application/json' in request.headers.get('Accept', '')
    )


def _annotate_posts(queryset, current_user):
    """Attach likes_count, comments_count, is_liked, and prefetched comments."""
    comments_qs = Comment.objects.select_related('user').order_by('created_at')
    return (
        queryset.select_related('user')
        .prefetch_related(Prefetch('comments', queryset=comments_qs))
        .annotate(
            likes_count=Count('likes', distinct=True),
            comments_count=Count('comments', distinct=True),
            is_liked=Exists(
                Like.objects.filter(post=OuterRef('pk'), user=current_user)
            ),
        )
        .order_by('-created_at')
    )


def register_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = RegisterForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Welcome to ConnectHub, {user.username}!')
            return redirect('home')
    else:
        form = RegisterForm()

    return render(request, 'register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'Welcome back, {user.username}!')
            next_url = request.GET.get('next')
            return redirect(next_url if next_url else 'home')
    else:
        form = LoginForm()

    return render(request, 'login.html', {'form': form})


@login_required
@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('login')


@login_required
def home(request):
    posts = _annotate_posts(Post.objects.all(), request.user)
    following_ids = set(
        Follow.objects.filter(follower=request.user).values_list('following_id', flat=True)
    )
    suggested_users = (
        User.objects.exclude(pk=request.user.pk)
        .exclude(pk__in=following_ids)
        .annotate(followers_total=Count('followers', distinct=True))
        .order_by('-followers_total', '-date_joined')[:5]
    )
    comment_form = CommentForm()

    return render(
        request,
        'home.html',
        {
            'posts': posts,
            'following_ids': following_ids,
            'suggested_users': suggested_users,
            'comment_form': comment_form,
            'active_nav': 'home',
        },
    )


@login_required
def explore(request):
    posts = _annotate_posts(Post.objects.all(), request.user)
    return render(
        request,
        'home.html',
        {
            'posts': posts,
            'explore_mode': True,
            'following_ids': set(
                Follow.objects.filter(follower=request.user).values_list('following_id', flat=True)
            ),
            'comment_form': CommentForm(),
            'active_nav': 'explore',
        },
    )


@login_required
def profile_view(request, username):
    profile_user = get_object_or_404(User, username=username)
    posts = _annotate_posts(Post.objects.filter(user=profile_user), request.user)
    is_own_profile = request.user == profile_user
    is_following = (
        not is_own_profile
        and Follow.objects.filter(follower=request.user, following=profile_user).exists()
    )

    context = {
        'profile_user': profile_user,
        'posts': posts,
        'posts_count': posts.count(),
        'followers_count': Follow.objects.filter(following=profile_user).count(),
        'following_count': Follow.objects.filter(follower=profile_user).count(),
        'is_own_profile': is_own_profile,
        'is_following': is_following,
        'comment_form': CommentForm(),
        'active_nav': 'profile' if is_own_profile else '',
    }
    return render(request, 'profile.html', context)


@login_required
def edit_profile(request):
    if request.method == 'POST':
        form = EditProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your profile has been updated.')
            return redirect('profile', username=request.user.username)
    else:
        form = EditProfileForm(instance=request.user)

    return render(
        request,
        'edit_profile.html',
        {
            'form': form,
            'active_nav': 'profile',
        },
    )


@login_required
def create_post(request):
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.user = request.user
            post.save()
            messages.success(request, 'Your post is now live!')
            return redirect('home')
    else:
        form = PostForm()

    return render(
        request,
        'create_post.html',
        {
            'form': form,
            'active_nav': 'create',
        },
    )


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.user != request.user:
        return HttpResponseForbidden('You do not have permission to edit this post.')

    if request.method == 'POST':
        form = EditPostForm(request.POST, instance=post)
        if form.is_valid():
            form.save()
            messages.success(request, 'Post caption updated.')
            return redirect('profile', username=request.user.username)
    else:
        form = EditPostForm(instance=post)

    return render(
        request,
        'create_post.html',
        {
            'form': form,
            'editing_post': post,
            'active_nav': 'create',
        },
    )


@login_required
@require_POST
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.user != request.user:
        if _is_ajax(request):
            return JsonResponse({'error': 'Permission denied.'}, status=403)
        return HttpResponseForbidden('You do not have permission to delete this post.')

    post.delete()
    if _is_ajax(request):
        return JsonResponse({'deleted': True, 'post_id': post_id})

    messages.success(request, 'Post deleted.')
    return redirect('profile', username=request.user.username)


@login_required
@require_POST
def toggle_like(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    like, created = Like.objects.get_or_create(user=request.user, post=post)
    if not created:
        like.delete()
        liked = False
    else:
        liked = True

    likes_count = Like.objects.filter(post=post).count()
    if _is_ajax(request):
        return JsonResponse({'liked': liked, 'likes_count': likes_count})

    return redirect(request.META.get('HTTP_REFERER', 'home'))


@login_required
@require_POST
def add_comment(request, post_id):
    post = get_object_or_404(Post, pk=post_id)

    if request.content_type == 'application/json':
        try:
            payload = json.loads(request.body.decode('utf-8'))
        except (ValueError, UnicodeDecodeError):
            return JsonResponse({'error': 'Invalid JSON payload.'}, status=400)
        form = CommentForm(payload)
    else:
        form = CommentForm(request.POST)

    if form.is_valid():
        comment = form.save(commit=False)
        comment.user = request.user
        comment.post = post
        comment.save()
        comments_count = Comment.objects.filter(post=post).count()

        if _is_ajax(request):
            return JsonResponse(
                {
                    'id': comment.pk,
                    'username': comment.user.username,
                    'avatar_url': comment.user.avatar_url,
                    'profile_url': reverse('profile', args=[comment.user.username]),
                    'delete_url': reverse('delete_comment', args=[comment.pk]),
                    'content': comment.content,
                    'created_at': f'{timesince(comment.created_at)} ago',
                    'comments_count': comments_count,
                    'can_delete': True,
                },
                status=201,
            )
        messages.success(request, 'Comment added.')
    elif _is_ajax(request):
        return JsonResponse(
            {'error': form.errors.get('content', ['Invalid comment.'])[0]},
            status=400,
        )
    else:
        messages.error(request, 'Comment cannot be empty.')

    return redirect(request.META.get('HTTP_REFERER', 'home'))


@login_required
@require_POST
def delete_comment(request, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id)
    if comment.user != request.user:
        if _is_ajax(request):
            return JsonResponse({'error': 'Permission denied.'}, status=403)
        return HttpResponseForbidden('You do not have permission to delete this comment.')

    post = comment.post
    comment.delete()
    comments_count = Comment.objects.filter(post=post).count()

    if _is_ajax(request):
        return JsonResponse(
            {
                'deleted': True,
                'comment_id': comment_id,
                'comments_count': comments_count,
            }
        )

    messages.success(request, 'Comment deleted.')
    return redirect(request.META.get('HTTP_REFERER', 'home'))


@login_required
@require_POST
def toggle_follow(request, username):
    target_user = get_object_or_404(User, username=username)
    if target_user == request.user:
        if _is_ajax(request):
            return JsonResponse({'error': 'You cannot follow yourself.'}, status=400)
        messages.error(request, 'You cannot follow yourself.')
        return redirect('profile', username=username)

    existing = Follow.objects.filter(follower=request.user, following=target_user).first()
    if existing:
        existing.delete()
        is_following = False
    else:
        try:
            Follow.objects.create(follower=request.user, following=target_user)
            is_following = True
        except ValidationError as exc:
            if _is_ajax(request):
                return JsonResponse({'error': str(exc)}, status=400)
            messages.error(request, str(exc))
            return redirect('profile', username=username)

    followers_count = Follow.objects.filter(following=target_user).count()
    following_count = Follow.objects.filter(follower=target_user).count()

    if _is_ajax(request):
        return JsonResponse(
            {
                'following': is_following,
                'followers_count': followers_count,
                'following_count': following_count,
                'username': target_user.username,
            }
        )

    return redirect(request.META.get('HTTP_REFERER', 'home'))


@login_required
def search_users(request):
    query = request.GET.get('q', '').strip()
    following_ids = set(
        Follow.objects.filter(follower=request.user).values_list('following_id', flat=True)
    )

    users_qs = User.objects.exclude(pk=request.user.pk)
    if query:
        users_qs = users_qs.filter(
            Q(username__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
        )

    users = users_qs.annotate(
        followers_total=Count('followers', distinct=True),
        posts_total=Count('posts', distinct=True),
    ).order_by('-followers_total', 'username')

    return render(
        request,
        'search.html',
        {
            'query': query,
            'users': users,
            'following_ids': following_ids,
            'active_nav': 'search',
        },
    )


@login_required
def followers_list(request, username):
    profile_user = get_object_or_404(User, username=username)
    follower_ids = Follow.objects.filter(following=profile_user).values_list('follower_id', flat=True)
    users = User.objects.filter(pk__in=follower_ids).annotate(
        followers_total=Count('followers', distinct=True),
        posts_total=Count('posts', distinct=True),
    )
    following_ids = set(
        Follow.objects.filter(follower=request.user).values_list('following_id', flat=True)
    )

    return render(
        request,
        'followers.html',
        {
            'profile_user': profile_user,
            'users': users,
            'list_type': 'followers',
            'following_ids': following_ids,
            'active_nav': 'followers' if request.user == profile_user else '',
        },
    )


@login_required
def following_list(request, username):
    profile_user = get_object_or_404(User, username=username)
    followed_ids = Follow.objects.filter(follower=profile_user).values_list('following_id', flat=True)
    users = User.objects.filter(pk__in=followed_ids).annotate(
        followers_total=Count('followers', distinct=True),
        posts_total=Count('posts', distinct=True),
    )
    following_ids = set(
        Follow.objects.filter(follower=request.user).values_list('following_id', flat=True)
    )

    return render(
        request,
        'followers.html',
        {
            'profile_user': profile_user,
            'users': users,
            'list_type': 'following',
            'following_ids': following_ids,
            'active_nav': 'following' if request.user == profile_user else '',
        },
    )
