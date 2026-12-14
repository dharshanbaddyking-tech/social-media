import os
from PIL import Image, UnidentifiedImageError
from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.exceptions import ValidationError

from .models import Comment, Post, User

MAX_IMAGE_SIZE_MB = 5
MAX_IMAGE_SIZE_BYTES = MAX_IMAGE_SIZE_MB * 1024 * 1024
ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}


def validate_image_file(image):
    """Validate uploaded image extension, size, and integrity."""
    if not image:
        return image

    ext = os.path.splitext(image.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            f'Unsupported file type "{ext}". Allowed types: JPG, JPEG, PNG, GIF, WEBP.'
        )

    if image.size > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError(f'Image size must not exceed {MAX_IMAGE_SIZE_MB} MB.')

    try:
        img = Image.open(image)
        img.verify()
        image.seek(0)
    except (UnidentifiedImageError, OSError, ValueError):
        raise ValidationError('The uploaded file is not a valid image.')

    return image


class RegisterForm(UserCreationForm):
    """User registration form with email and optional profile picture."""

    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'placeholder': 'you@example.com',
            'autocomplete': 'email',
        }),
    )
    first_name = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'First name (optional)'}),
    )
    last_name = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Last name (optional)'}),
    )
    profile_picture = forms.ImageField(
        required=False,
        widget=forms.FileInput(attrs={'accept': 'image/*'}),
    )

    class Meta:
        model = User
        fields = (
            'username',
            'email',
            'first_name',
            'last_name',
            'profile_picture',
            'password1',
            'password2',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({
            'placeholder': 'Choose a username',
            'autocomplete': 'username',
        })
        self.fields['password1'].widget.attrs.update({
            'placeholder': 'Create a strong password',
            'autocomplete': 'new-password',
        })
        self.fields['password2'].widget.attrs.update({
            'placeholder': 'Confirm your password',
            'autocomplete': 'new-password',
        })

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError('An account with this email already exists.')
        return email

    def clean_profile_picture(self):
        return validate_image_file(self.cleaned_data.get('profile_picture'))


class LoginForm(AuthenticationForm):
    """Styled login form."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({
            'placeholder': 'Username',
            'autocomplete': 'username',
        })
        self.fields['password'].widget.attrs.update({
            'placeholder': 'Password',
            'autocomplete': 'current-password',
        })


class EditProfileForm(forms.ModelForm):
    """Form for editing own profile details."""

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'bio', 'profile_picture')
        widgets = {
            'first_name': forms.TextInput(attrs={'placeholder': 'First name'}),
            'last_name': forms.TextInput(attrs={'placeholder': 'Last name'}),
            'email': forms.EmailInput(attrs={'placeholder': 'Email address'}),
            'bio': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'Tell people about yourself...',
                'maxlength': 500,
            }),
            'profile_picture': forms.FileInput(attrs={'accept': 'image/*'}),
        }

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise ValidationError('This email is already in use by another account.')
        return email

    def clean_profile_picture(self):
        return validate_image_file(self.cleaned_data.get('profile_picture'))


class PostForm(forms.ModelForm):
    """Form for creating a new post."""

    class Meta:
        model = Post
        fields = ('image', 'caption')
        widgets = {
            'image': forms.FileInput(attrs={'accept': 'image/*'}),
            'caption': forms.Textarea(attrs={
                'rows': 3,
                'placeholder': 'Write a caption...',
                'maxlength': 2200,
            }),
        }

    def clean_image(self):
        image = self.cleaned_data.get('image')
        if not image:
            raise ValidationError('Please select an image to share.')
        return validate_image_file(image)


class EditPostForm(forms.ModelForm):
    """Form for editing an existing post caption."""

    class Meta:
        model = Post
        fields = ('caption',)
        widgets = {
            'caption': forms.Textarea(attrs={
                'rows': 3,
                'placeholder': 'Update your caption...',
                'maxlength': 2200,
            }),
        }


class CommentForm(forms.ModelForm):
    """Form for adding a comment."""

    class Meta:
        model = Comment
        fields = ('content',)
        widgets = {
            'content': forms.TextInput(attrs={
                'placeholder': 'Add a comment...',
                'maxlength': 1000,
            }),
        }

    def clean_content(self):
        content = self.cleaned_data.get('content', '').strip()
        if not content:
            raise ValidationError('Comment cannot be empty.')
        return content
