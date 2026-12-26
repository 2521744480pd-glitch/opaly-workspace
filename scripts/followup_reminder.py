#!/usr/bin/env python3
"""客户跟进提醒脚本（OPALY 出口客户开发用）

用法：
    python3 followup_reminder.py leads.csv
    python3 followup_reminder.py leads.csv --today 2026-12-28

CSV 列（表头必须一致）：
    name,region,first_contact,last_contact,touch_count,replied,note
    - region: NA（北美）或 SEA（东南亚港台）
    - 日期格式 YYYY-MM-DD
    - replied: yes/no，yes 表示已真人回复，不再自动提醒跟进
    - touch_count: 已触达次数（首触=1）

规则：
    - 未回复客户每 4-5 天跟进一次（默认 5 天到期提醒）
    - 北美客户在圣诞假期（12-24 至次年 01-01）不提醒，顺延到 01-02
    - 已触达 3 次仍未回复的单独列出，建议换角度或暂停
    - 检查重名客户，防止重复联系
"""
import argparse
import csv
import sys
from datetime import date, timedelta

FOLLOWUP_INTERVAL_DAYS = 5
MAX_TOUCHES = 3


def parse_date(text):
    return date.fromisoformat(text.strip())


def adjust_for_na_holiday(d, region):
    """北美圣诞假期顺延到 1 月 2 日。"""
    if region.upper() != "NA":
        return d
    # 12-24 ~ 12-31 -> 次年 01-02；01-01 -> 当年 01-02
    if d.month == 12 and d.day >= 24:
        return date(d.year + 1, 1, 2)
    if d.month == 1 and d.day == 1:
        return date(d.year, 1, 2)
    return d


def main():
    parser = argparse.ArgumentParser(description="客户跟进提醒")
    parser.add_argument("csv_file", help="客户名单 CSV 文件")
    parser.add_argument("--today", help="指定今天日期 YYYY-MM-DD（默认系统日期）")
    args = parser.parse_args()

    today = parse_date(args.today) if args.today else date.today()

    with open(args.csv_file, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    # 重名检查
    seen = {}
    duplicates = []
    for r in rows:
        key = r["name"].strip().lower()
        if key in seen:
            duplicates.append(r["name"])
        seen[key] = r

    due, upcoming, exhausted, replied = [], [], [], []
    for r in rows:
        if r.get("replied", "").strip().lower() == "yes":
            replied.append(r)
            continue
        touches = int(r["touch_count"] or 0)
        last = parse_date(r["last_contact"])
        next_due = adjust_for_na_holiday(
            last + timedelta(days=FOLLOWUP_INTERVAL_DAYS), r.get("region", "")
        )
        item = (next_due, r, touches)
        if touches >= MAX_TOUCHES:
            exhausted.append(item)
        elif next_due <= today:
            due.append(item)
        elif next_due <= today + timedelta(days=3):
            upcoming.append(item)

    print(f"=== 跟进提醒（{today}）共 {len(rows)} 家客户 ===")
    if duplicates:
        print(f"\n⚠️ 重名客户（防重复联系）: {', '.join(duplicates)}")

    print(f"\n🔴 今天该跟进（{len(due)} 家）:")
    for next_due, r, touches in sorted(due, key=lambda x: x[0]):
        overdue = (today - next_due).days
        tag = f"逾期{overdue}天" if overdue else "今天到期"
        print(f"  - {r['name']} [{r['region']}] 第{touches + 1}次触达，{tag}，上次 {r['last_contact']} {r.get('note','')}")

    print(f"\n🟡 未来3天到期（{len(upcoming)} 家）:")
    for next_due, r, touches in sorted(upcoming, key=lambda x: x[0]):
        print(f"  - {r['name']} [{r['region']}] {next_due} 第{touches + 1}次触达")

    print(f"\n⚪ 已触达{MAX_TOUCHES}次未回复（{len(exhausted)} 家，建议换角度或暂停）:")
    for next_due, r, touches in sorted(exhausted, key=lambda x: x[0]):
        print(f"  - {r['name']} [{r['region']}] 上次 {r['last_contact']}")

    print(f"\n🟢 已真人回复（{len(replied)} 家，单独维护）:")
    for r in replied:
        print(f"  - {r['name']} [{r['region']}] {r.get('note','')}")


if __name__ == "__main__":
    main()
