"""Compare working days and days off in the UCI Bike Sharing dataset."""

import argparse
import csv
from collections import defaultdict
from datetime import date, timedelta
from io import TextIOWrapper
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

from scitex_stats.correct import correct_fdr
from scitex_stats.tests import test_ttest_rel


def read_rows(archive, name):
    with archive.open(name) as raw:
        return list(csv.DictReader(TextIOWrapper(raw, encoding="utf-8")))


def week_start(day):
    return day - timedelta(days=day.weekday())


def matched_means(by_group, weeks):
    return [
        (mean(working), mean(off))
        for week in weeks
        if (working := by_group.get((week, 1))) and (off := by_group.get((week, 0)))
    ]


def compare_hours(hourly, weeks):
    by_hour = [defaultdict(list) for _ in range(24)]
    for row in hourly:
        week = week_start(date.fromisoformat(row["dteday"]))
        by_hour[int(row["hr"])][week, int(row["workingday"])].append(int(row["cnt"]))

    results = []
    for hour, groups in enumerate(by_hour):
        working, off = zip(*matched_means(groups, weeks))
        test = test_ttest_rel(working, off)
        results.append(
            {
                "hour": hour,
                "weeks": len(working),
                "working_day": mean(working),
                "day_off": mean(off),
                "pvalue": test["pvalue"],
            }
        )
    return correct_fdr(results, method="by", alpha=0.05, verbose=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="UCI Bike Sharing Dataset ZIP")
    parser.add_argument("out", type=Path, help="Directory for generated CSV files")
    args = parser.parse_args()

    with ZipFile(args.archive) as archive:
        daily = read_rows(archive, "day.csv")
        hourly = read_rows(archive, "hour.csv")

    days_by_week = defaultdict(set)
    daily_groups = defaultdict(list)
    for row in daily:
        day = date.fromisoformat(row["dteday"])
        week = week_start(day)
        days_by_week[week].add(day)
        daily_groups[week, int(row["workingday"])].append(int(row["cnt"]))
    weeks = sorted(week for week, days in days_by_week.items() if len(days) == 7)
    daily_pairs = matched_means(daily_groups, weeks)
    result = compare_hours(hourly, weeks)

    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "paired.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("Working day", "Day off"))
        writer.writerows(daily_pairs)

    fields = (
        "hour",
        "weeks",
        "working_day",
        "day_off",
        "pvalue",
        "pvalue_adjusted",
        "rejected",
    )
    with (args.out / "hourly.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(result)

    working, off = zip(*daily_pairs)
    print(
        f"Daily comparison: {len(daily_pairs)} paired weeks, p={test_ttest_rel(working, off)['pvalue']:.3f}"
    )
    print(f"Hourly observations: {len(hourly)}")
    print(
        f"Hourly differences at 5% before adjustment: {sum(row['pvalue'] < 0.05 for row in result)} of {len(result)}"
    )
    print(
        f"Hourly differences after BY adjustment: {sum(row['rejected'] for row in result)} of {len(result)}"
    )


if __name__ == "__main__":
    main()
