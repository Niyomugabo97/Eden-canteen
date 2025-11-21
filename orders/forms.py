# orders/forms.py
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import Item, Order

User = get_user_model()


class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = [
            "category",
            "name",
            "description",
            "price",
            "image",
            "available",
            "stock",
        ]


class LoginForm(AuthenticationForm):
    username = forms.CharField(label="Email or username")

    def clean(self):
        """Allow users to login using either their username or email address.

        If the provided identifier looks like an email, attempt to find the
        corresponding user and replace the username field with the actual
        username before delegating to the parent clean method.
        """
        username = self.cleaned_data.get("username")
        password = self.cleaned_data.get("password")

        if username and "@" in username:
            # try to resolve email to a username
            try:
                user = User.objects.filter(email__iexact=username.strip()).first()
                if user:
                    # replace the username value with the real username so
                    # AuthenticationForm.authenticate will work as expected
                    self.cleaned_data["username"] = user.username
            except Exception:
                pass

        return super().clean()


class OrderForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ["full_name", "phone", "address"]


class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")
