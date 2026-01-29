"""
Forms for the news application.
"""
from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import CustomUser, Article, Newsletter, Publisher


class CustomUserCreationForm(UserCreationForm):
    """Form for creating a new user with custom fields."""
    email = forms.EmailField(required=True)
    
    class Meta:
        model = CustomUser
        fields = ['username', 'email', 'password1', 'password2', 'role',
                  'first_name', 'last_name', 'bio', 'profile_picture']
        widgets = {
            'bio': forms.Textarea(attrs={'rows': 3}),
        }

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
        return user


class LoginForm(forms.Form):
    """Simple login form."""
    username = forms.CharField(max_length=150)
    password = forms.CharField(widget=forms.PasswordInput)


class ArticleForm(forms.ModelForm):
    """Form for creating/updating articles."""
    
    class Meta:
        model = Article
        fields = ['title', 'summary', 'content', 'publisher', 'featured_image']
        widgets = {
            'summary': forms.Textarea(attrs={'rows': 3}),
            'content': forms.Textarea(attrs={'rows': 10}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Filter publishers based on journalist's affiliations and require selection
        if user and user.role == 'journalist':
            aff_qs = user.affiliated_publishers.all()
            if aff_qs.exists():
                self.fields['publisher'].queryset = aff_qs
                self.fields['publisher'].help_text = 'Select a publisher or leave blank for independent article'
            else:
                # Fallback: allow choosing from all publishers when no affiliations exist
                from .models import Publisher
                self.fields['publisher'].queryset = Publisher.objects.all()
                self.fields['publisher'].help_text = 'No affiliations set; select a publisher (your affiliation will be added) or leave blank for independent article'
            self.fields['publisher'].required = False


class ArticleApprovalForm(forms.ModelForm):
    """Form for editors to approve articles."""
    
    class Meta:
        model = Article
        fields = ['is_approved']
        widgets = {
            'is_approved': forms.CheckboxInput(),
        }


class NewsletterForm(forms.ModelForm):
    """Form for creating/updating newsletters."""

    class Meta:
        model = Newsletter
        fields = ['title', 'content', 'publisher']
        widgets = {
            'content': forms.Textarea(attrs={'rows': 10}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        # Filter publishers based on journalist's affiliations and make optional
        if user and user.role == 'journalist':
            aff_qs = user.affiliated_publishers.all()
            if aff_qs.exists():
                self.fields['publisher'].queryset = aff_qs
                self.fields['publisher'].help_text = 'Select a publisher or leave blank to send independently'
            else:
                from .models import Publisher as Pub
                self.fields['publisher'].queryset = Pub.objects.all()
                self.fields['publisher'].help_text = 'No affiliations set; select a publisher (your affiliation may be added) or leave blank'
            self.fields['publisher'].required = False


class PublisherForm(forms.ModelForm):
    """Form for creating/updating publishers."""

    class Meta:
        model = Publisher
        fields = ['name', 'description', 'logo', 'website']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
        }
