"""Optionally check the four bundled US factual extracts against DOE/EPA records.

Run from any directory with Python 3.11+. This development utility requires
network access; the dashboard and packaged demos remain fully offline.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline', action='store_true', help='Validate the bundled reference structure without fetching records')
    args = parser.parse_args()
    path = Path(__file__).resolve().parents[1] / 'docs' / 'us-fueleconomy-reference.json'
    reference = json.loads(path.read_text(encoding='utf-8'))
    problems = []
    for record in reference['records']:
        expected = record['fields']
        if expected['id'] != record['id'] or expected['year'] != '2024':
            problems.append(record['id'] + ': invalid snapshot identity')
        if args.offline:
            continue
        try:
            request = urllib.request.Request(record['url'], headers={'User-Agent': 'VehicleBenchmarkReferenceVerifier/0.2'})
            with urllib.request.urlopen(request, timeout=30) as response:
                actual = {item.tag: item.text for item in ET.fromstring(response.read()) if len(item) == 0}
            for key, value in expected.items():
                if actual.get(key) != value:
                    problems.append(f"{record['id']}.{key}: snapshot={value!r}, current={actual.get(key)!r}")
        except (OSError, ET.ParseError, urllib.error.URLError) as error:
            problems.append(f"{record['id']}: could not verify: {error}")
    result = {'status': 'passed' if not problems else 'review_required',
              'mode': 'offline snapshot' if args.offline else 'live official records',
              'retrieved_on': reference['retrieved_on'], 'records': len(reference['records']),
              'problems': problems}
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
