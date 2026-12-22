from typing import Any

from sqlalchemy import select

from app.db.repository import BaseRepository
from app.modules.platform.models import PlatformSetting


class SettingRepository(BaseRepository[PlatformSetting]):
    model = PlatformSetting

    def stored(self) -> dict[str, Any]:
        return {row.key: row.value for row in self.db.scalars(select(PlatformSetting))}

    def get_for_update(self, key: str) -> PlatformSetting | None:
        return self.db.get(PlatformSetting, key, with_for_update=True)
