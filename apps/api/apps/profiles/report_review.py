from django import forms

from .models import ContentReport


class ReportDecisionForm(forms.Form):
    revision = forms.IntegerField(min_value=0, widget=forms.HiddenInput)
    decision = forms.ChoiceField(label="Decision")
    note = forms.CharField(
        required=False,
        max_length=1000,
        label="Staff note",
        widget=forms.Textarea(
            attrs={"rows": 4, "aria-describedby": "report-note-help"}
        ),
    )

    def __init__(self, report, revision, data=None):
        super().__init__(data, initial={"revision": revision})
        self.current_revision = revision
        status = ContentReport.Status
        choices = {
            status.NEW: ((status.REVIEWING, "Start review"),),
            status.REVIEWING: (
                (status.RESOLVED, "Resolve report"),
                (status.DISMISSED, "Dismiss report"),
            ),
            status.RESOLVED: ((status.REVIEWING, "Reopen review"),),
            status.DISMISSED: ((status.REVIEWING, "Reopen review"),),
        }
        self.fields["decision"].choices = [
            ("", "Choose a decision"),
            *choices[report.status],
        ]

    def clean(self):
        values = super().clean()
        if "revision" in values and values["revision"] != self.current_revision:
            raise forms.ValidationError(
                "Another decision was saved. Reload the report before trying again."
            )
        if values.get("decision") in (
            ContentReport.Status.RESOLVED,
            ContentReport.Status.DISMISSED,
        ) and not values.get("note"):
            self.add_error("note", "Enter a note explaining this decision.")
        return values
