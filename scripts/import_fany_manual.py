"""手動で取得したFANYチケットのデータ(data/fany_manual.json)を events.json に反映する。

FANYは2026-10-22以降、GitHub Actions(クラウド)からのアクセスをHTTP 403で
拒否しているため自動取得できない。そこでユーザーのPCのブラウザで検索結果を
読み取って data/fany_manual.json に保存し、このスクリプトで取り込む
(2026-12-07〜。週1回程度、ユーザーが依頼したときに実施)。

- 既存のFANY分(src: fany_ticket)は今回のデータで丸ごと入れ替える。
- 同じ日・同名の公演が他の情報源(名古屋よしもと等)にあれば、販売状況の
  分かるFANY側を残して他方を外す(毎日の自動更新と同じ考え方)。
  ただしイープラスは毎日の更新で優先されるため外さない。
- scrape_status.json の manual.FANY に取り込み日と件数を記録する。
  毎日の自動更新はこの記録を引き継ぎ、14日以上手動更新が無いと通知する。

使い方: python scripts/import_fany_manual.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import update_events as u  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MANUAL_PATH = ROOT / "data" / "fany_manual.json"
KEEP_SOURCES = {"fany_ticket", "eplus_aichi", "eplus_gifu", "eplus_mie"}


def main() -> None:
    today = datetime.now(timezone(timedelta(hours=9))).date().isoformat()
    manual = json.loads(MANUAL_PATH.read_text(encoding="utf-8"))
    total = sum(len(v) for v in manual.get("performances", {}).values())
    if total == 0:
        # 読み取りに失敗した(PCからも拒否された等)可能性が高い。既存のFANY分を
        # 消さないよう、何も変更せずに終了する。
        sys.exit("FANYの読み取り結果が0件のため反映を中止しました（既存データは変更していません）")
    data = json.loads(u.EVENTS_PATH.read_text(encoding="utf-8"))
    existing = data["events"]
    old_cities = {
        (e["date"], e["title"]): e.get("city", "")
        for e in existing if e.get("src") == "fany_ticket"
    }

    fany = []
    for code, performances in manual["performances"].items():
        for performance in performances:
            event = u.normalize(performance, u.PREFS[code], old_cities)
            if event and event["date"] >= today:
                fany.append(event)

    fany_keys: dict[str, list[str]] = {}
    for e in fany:
        fany_keys.setdefault(e["date"], []).append(u._title_key(e["title"]))

    def duplicates_fany(e: dict) -> bool:
        key = u._title_key(e["title"])
        return any(
            len(key) >= 3 and len(k) >= 3 and (key in k or k in key)
            for k in fany_keys.get(e["date"], [])
        )

    kept, dropped = [], 0
    for e in existing:
        if e.get("src") == "fany_ticket":
            continue
        if e.get("src") not in KEEP_SOURCES and duplicates_fany(e):
            dropped += 1
            continue
        kept.append(e)

    unique = {}
    for e in kept + fany:
        unique[(e["date"], e["title"], e["venue"])] = e
    data["events"] = sorted(
        unique.values(),
        key=lambda e: (e.get("date", ""), e.get("pref", ""), e.get("title", "")),
    )
    data["last_updated"] = today
    data["last_updated_note"] = (
        f"FANYチケットを手動で更新（{manual['fetched_at']}取得）"
    )
    u.EVENTS_PATH.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    status = json.loads(u.STATUS_PATH.read_text(encoding="utf-8"))
    fany_count = sum(1 for e in data["events"] if e["src"] == "fany_ticket")
    status.setdefault("manual", {})["FANY"] = {
        "date": manual["fetched_at"], "count": fany_count,
    }
    u.STATUS_PATH.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"FANY {fany_count}件を反映（重複のため他の情報源から{dropped}件を整理）。"
        f"掲載は合計{len(data['events'])}件"
    )


if __name__ == "__main__":
    main()
