from django import forms
from django.contrib.auth.models import Group
from .models import MonthlyDocument


class MonthlyDocumentUploadForm(forms.ModelForm):
    class Meta:
        model = MonthlyDocument
        fields = ['group', 'title', 'year', 'month', 'pdf_file']
        widgets = {
            'group': forms.Select(attrs={'class': 'form-select'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Receiving Log'}),
            'year': forms.Select(attrs={'class': 'form-select'}),
            'month': forms.Select(attrs={'class': 'form-select'}),
            'pdf_file': forms.ClearableFileInput(attrs={'class': 'form-control', 'accept': '.pdf'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['group'].queryset = Group.objects.all().order_by('name')
        self.fields['group'].required = True
        self.fields['group'].empty_label = "Select a Group / Company"
