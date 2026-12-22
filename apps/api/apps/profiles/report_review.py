from django import forms

from .models import ContentReport


class ReportDecisionForm(forms.Form):
    revision = forms.IntegerField(min_value=0, widget=forms.HiddenInput)
    decision = forms.ChoiceField(label="Decision")
    action = forms.ChoiceField(label="Public visibility", required=False)
    target = forms.CharField(
        required=False, label="Match a listing", max_length=60,
        help_text="To hide a listing enter profile:ID, agency:ID or person:ID. Verify the ID before saving.",
    )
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
        self.report = report
        if report.scope != "request":
            del self.fields["target"]
        self.fields["action"].choices = [
            ("", "Leave visibility unchanged"),
            ("release", "Release this hold") if report.held else ("hold", "Hide immediately"),
        ]
        self.current_revision = revision
        status = ContentReport.Status
        choices = {
            status.NEW: ((status.REVIEWING, "Start review"),),
            status.REVIEWING: (
                (status.REVIEWING, "Continue review and update visibility"),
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
        action = values.get("action")
        if not action and values.get("decision") == self.report.status:
            self.add_error("action", "Choose a visibility change.")
        if action and not values.get("note"):
            self.add_error("note", "Explain this visibility change.")
        if values.get("decision") == ContentReport.Status.DISMISSED and (
            action == "hold" or (self.report.held and action != "release")
        ):
            self.add_error("action", "Release this hold before dismissing the report.")
        if self.report.scope == "request" and action == "hold":
            from django.core.exceptions import ValidationError

            from apps.locations.models import AgencyRosterEntry, MassageAgency

            from .models import Profile

            kind, _, pk = values.get("target", "").partition(":")
            model = {"profile": Profile, "agency": MassageAgency, "person": AgencyRosterEntry}.get(kind)
            try:
                target = model.objects.filter(pk=pk).first() if model else None
            except (ValueError, OverflowError, ValidationError):
                target = None
            if not target or (kind == "person" and target.profile_id):
                self.add_error("target", "Use a valid listing or managed member ID.")
            else:
                values["match"] = {kind: target, "scope": kind}
                if kind == "person":
                    values["match"]["agency"] = target.agency
        elif action == "hold" and not getattr(self.report, f"{self.report.scope}_id", None):
            self.add_error("action", "This listing has been removed.")
        return values
