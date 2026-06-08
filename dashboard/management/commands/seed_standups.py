from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from core.services import log_action
from dashboard.models import StandupEntry


class Command(BaseCommand):
    help = "Create realistic standup entries for the seeded Mentiova team."

    def handle(self, *args, **kwargs):
        from accounts.utils import get_ceo_user
        ceo = get_ceo_user()
        users_qs = User.objects.all()
        if ceo:
            users_qs = users_qs.exclude(id=ceo.id)
        else:
            users_qs = users_qs.exclude(username__iexact="amit")
        users = list(users_qs.order_by("username"))
        if not users:
            raise CommandError("No team members found. Run python manage.py seed_team first.")

        today = timezone.localdate()
        samples = {
            "vishal": (
                "Closed launch requirements with Amit and reviewed pending operations tasks.",
                "Prepare QA checklist and coordinate handoff items.",
                "Waiting on dashboard completion for final documentation screenshots.",
            ),
            "ishita": (
                "Updated operations launch plan and checked ownership coverage.",
                "Review testing checklist and validate member workflow.",
                "No blockers.",
            ),
            "suraj": (
                "Reviewed dependency workflow and readiness dashboard behavior.",
                "Complete CEO dashboard review and fix high priority defects.",
                "Testing task must finish before defect closure can start.",
            ),
            "ritik": (
                "Implemented task status actions and checked standup form behavior.",
                "Finish standup edge cases and member task actions.",
                "Waiting for task workflow review.",
            ),
        }

        count = 0
        for user in users:
            yesterday, today_text, blockers = samples.get(
                user.username,
                (
                    "Completed assigned MVP work.",
                    "Continue current assigned tasks.",
                    "No blockers.",
                ),
            )
            for offset in [1, 0]:
                entry_date = today - timedelta(days=offset)
                StandupEntry.objects.update_or_create(
                    user=user,
                    date=entry_date,
                    defaults={
                        "yesterday_text": yesterday,
                        "today_text": today_text,
                        "blockers_text": blockers if offset == 0 else "No blockers.",
                    },
                )
                count += 1

        log_action(action="Seed Standups Created", target="StandupEntry", new_value=str(count))
        self.stdout.write(self.style.SUCCESS(f"Seeded {count} standup entries."))
