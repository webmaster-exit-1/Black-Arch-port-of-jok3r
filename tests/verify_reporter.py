#!/usr/bin/env python3
"""Standalone harness: build a tiny SQLite mission and render HTML via Reporter."""
import os
import sys
import tempfile
from unittest.mock import patch

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

# Import Config before any lib.db package import to avoid circular init
from lib.core.Config import *  # noqa: F401,F403

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from lib.db.Session import Base
from lib.db.Mission import Mission
from lib.db.Host import Host
from lib.db.Service import Service, Protocol
from lib.db.Result import Result
from lib.db.CommandOutput import CommandOutput
from lib.db.Vuln import Vuln
from lib.core.Settings import Settings
from lib.reporter.Reporter import Reporter
from lib.output.Output import Output
from lib.screenshoter.ScreenshotsProcessor import ScreenshotsProcessor


def main():
    engine = create_engine('sqlite:///:memory:')
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()

    mission = Mission(name='reporter-smoke', comment='harness')
    session.add(mission)
    session.flush()

    host = Host(
        ip='203.0.113.10',
        hostname='target.example',
        os='Linux',
        os_vendor='',
        os_family='Linux',
        mac='',
        vendor='',
        type='',
        comment='',
        mission_id=mission.id,
    )
    session.add(host)
    session.flush()

    svc = Service(
        name='http',
        name_original='http',
        port=8080,
        protocol=Protocol.TCP,
        url='http://203.0.113.10:8080/',
        up=True,
        banner='Apache-Coyote/1.1',
        html_title='JBoss',
        http_headers='Server: Apache-Coyote/1.1\n',
        web_technos='[]',
        comment='',
        host_id=host.id,
    )
    session.add(svc)
    session.flush()

    result = Result(category='vulnscan', check='jboss-vulnscan-multi', service_id=svc.id)
    session.add(result)
    session.flush()

    session.add(CommandOutput(
        cmdline='msfconsole -q -x "use auxiliary/scanner/http/jboss_vulnscan; run; exit"',
        output='[*] JBoss scan complete — sample harness output',
        outputraw='[*] JBoss scan complete — sample harness output',
        result_id=result.id,
    ))
    session.add(Vuln(name='Sample JBoss finding (harness)', service_id=svc.id))
    session.commit()

    print('Loading Settings (also validates configs)...')
    settings = Settings()

    outdir = tempfile.mkdtemp(prefix='jok3r-report-', dir=ROOT)
    print(f'Report output base: {outdir}')

    reporter = Reporter(
        mission='reporter-smoke',
        sqlsession=session,
        settings=settings,
        output_path=outdir,
        do_screens=False,
    )

    # Screenshot stack (Firefox/selenium) is unrelated to HTML reporting; stub it out.
    with patch.object(Output, 'prompt_confirm', return_value=False), \
         patch.object(ScreenshotsProcessor, 'run', return_value=None):
        ok = reporter.run()

    if not ok:
        print('Reporter.run() returned False', file=sys.stderr)
        return 1

    report_dir = reporter.output_path
    index = os.path.join(report_dir, 'index.html')
    if not os.path.isfile(index):
        print(f'Missing index.html under {report_dir}', file=sys.stderr)
        return 1

    index_html = open(index, encoding='utf-8', errors='replace').read()
    checks = {
        'mission name': 'reporter-smoke' in index_html,
        'host ip': '203.0.113.10' in index_html,
        'hostname': 'target.example' in index_html,
        'service http': 'http' in index_html.lower(),
        'vuln sample': 'Sample JBoss finding' in index_html,
    }

    results_pages = [f for f in os.listdir(report_dir) if f.startswith('results-') and f.endswith('.html')]
    if not results_pages:
        print('No results-*.html pages generated', file=sys.stderr)
        return 1

    results_html = open(os.path.join(report_dir, results_pages[0]), encoding='utf-8', errors='replace').read()
    checks['check name in results'] = 'jboss-vulnscan-multi' in results_html
    checks['command output in results'] = 'JBoss scan complete' in results_html

    for k, v in checks.items():
        print(f'  [{"OK" if v else "FAIL"}] {k}')

    print(f'Report directory: {report_dir}')
    print(f'index.html: {index}')
    print(f'results page: {os.path.join(report_dir, results_pages[0])}')

    failed = [k for k, v in checks.items() if not v]
    if failed:
        print('FAILED checks: ' + ', '.join(failed), file=sys.stderr)
        return 1

    print('Reporter verification SUCCESS')
    with open(os.path.join(ROOT, 'tests/last_report_path.txt'), 'w') as f:
        f.write(report_dir + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
