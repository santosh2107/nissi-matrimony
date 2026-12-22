"""Background notification work.

    python -m app.modules.notifications.jobs deliver        # send what is due, once
    python -m app.modules.notifications.jobs deliver loop   # keep sending (a worker),
                                                            # campaigns included
    python -m app.modules.notifications.jobs campaigns      # send due campaigns, once
    python -m app.modules.notifications.jobs remind         # daily: memberships ending

Several workers may run at once: each log is locked while it is sent, and a sent log
is never sent again. Reminders are keyed by subscription, so running twice is harmless.
"""

import logging
import sys
import time

from app.db.session import SessionLocal
from app.modules.notifications.campaigns import CampaignService
from app.modules.notifications.service import NotificationService

logger = logging.getLogger(__name__)

LOOP_PAUSE_SECONDS = 5


def deliver_once() -> dict[str, int]:
    with SessionLocal() as db:
        return NotificationService(db).deliver_due()


def campaigns_once() -> int:
    """Sends batches of due campaigns until none is due. Returns the notices added."""
    added = 0
    with SessionLocal() as db:
        service = CampaignService(db)
        while (batch := service.send_due()) is not None:
            added += batch
    return added


def remind() -> int:
    with SessionLocal() as db:
        return NotificationService(db).remind_expiring()


USAGE = "usage: python -m app.modules.notifications.jobs deliver [loop] | campaigns | remind"

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    arguments = sys.argv[1:]
    if arguments == ["remind"]:
        print(f"expiry reminders added: {remind()}")
    elif arguments == ["campaigns"]:
        print(f"campaign notices added: {campaigns_once()}")
    elif arguments == ["deliver"]:
        print(f"delivery: {deliver_once()}")
    elif arguments == ["deliver", "loop"]:
        while True:
            try:
                added = campaigns_once()
                if added:
                    logger.info("campaign notices added: %s", added)
                counts = deliver_once()
                if any(counts.values()):
                    logger.info("delivery: %s", counts)
            except Exception:
                logger.exception("Delivery round failed")
            time.sleep(LOOP_PAUSE_SECONDS)
    else:
        sys.exit(USAGE)
