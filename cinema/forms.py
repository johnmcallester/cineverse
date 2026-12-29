from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from .models import Movie, Screening

class CustomerCreationForm(UserCreationForm):
    email = forms.EmailField(required=True)
    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "email")
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
        return user

class StaffMovieForm(forms.ModelForm):
    class Meta:
        model = Movie
        fields = (
            "title", "slug", "synopsis", "poster_url", "backdrop_url",
            "genre", "runtime_minutes", "age_rating", "release_date",
            "is_published", "featured",
        )
        widgets = {
            "synopsis": forms.Textarea(attrs={"rows": 5}),
            "release_date": forms.DateInput(attrs={"type": "date"}),
        }

class StaffScreeningForm(forms.ModelForm):
    class Meta:
        model = Screening
        fields = ("movie", "hall", "starts_at", "ends_at", "is_published")
        widgets = {
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
        }
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["movie"].queryset = Movie.objects.order_by("title")
