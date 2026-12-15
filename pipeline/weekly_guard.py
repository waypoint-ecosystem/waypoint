"""Auto-merge step for the weekly pull (runs in GitHub Actions after the review PR is opened).
Merge when the week is routine; otherwise leave the PR open with a comment saying what needs a human look.
A merge made with the workflow's own token does not trigger other workflows, so this starts the site deploy itself."""
import json, os, subprocess, sys, time

ALLOWED = {'data/link_status.csv', 'data/page_fingerprints.json', 'reports/audit-queue.csv'}
pr, repo = os.environ['PR'], os.environ['GITHUB_REPOSITORY']

def gh(*a):
    return subprocess.run(['gh', *a], check=True, capture_output=True, text=True).stdout

files = json.loads(gh('api', 'repos/%s/pulls/%s/files?per_page=100' % (repo, pr)))
paths = [f['filename'] for f in files]
odd = [p for p in paths if p not in ALLOWED and not (p.startswith('reports/') and p.endswith('.md'))]
flags = json.load(open('weekly_flags.json'))
reasons = ['%d newly dead link(s)' % flags['newly_dead']] if flags['newly_dead'] else []
reasons += ['%d page(s) changed title or address' % flags['changed_pages']] if flags['changed_pages'] else []
reasons += ['%d possible new org(s) in the news' % flags['new_org_candidates']] if flags['new_org_candidates'] else []
reasons += ['unexpected files changed: ' + ', '.join(odd)] if odd else []

if reasons:
    body = ('**Held for review:** ' + '; '.join(reasons) + '. Everything else this week was routine. '
            'Merge to publish, or close to discard.\n\n---\n_WayPoint weekly auto-merge check_')
    gh('pr', 'comment', pr, '--repo', repo, '--body', body)
    print('Held:', reasons)
    sys.exit(0)

for attempt in range(6):   # GitHub needs a moment to work out mergeability on a fresh PR
    try:
        gh('pr', 'merge', pr, '--repo', repo, '--squash', '--delete-branch'); break
    except subprocess.CalledProcessError as e:
        if attempt == 5: print(e.stderr); raise
        time.sleep(20)
gh('workflow', 'run', 'pages.yml', '--repo', repo, '--ref', 'main')
print('Merged routine weekly PR #%s and started the site deploy.' % pr)
