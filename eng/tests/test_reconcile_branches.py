import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'eng/scripts/reconcile_branches.py'


class ReconcileBranchesTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.remote = self.directory / 'remote.git'
        self.seed = self.directory / 'seed'
        self.clone = self.directory / 'clone'
        self.env = {
            **os.environ,
            'GIT_CONFIG_GLOBAL': os.devnull,
            'GIT_CONFIG_NOSYSTEM': '1',
            'GIT_AUTHOR_NAME': 'Template Test',
            'GIT_AUTHOR_EMAIL': 'template@example.invalid',
            'GIT_COMMITTER_NAME': 'Template Test',
            'GIT_COMMITTER_EMAIL': 'template@example.invalid',
            'GIT_TERMINAL_PROMPT': '0',
        }

    def git(self, *args, cwd=None, stdin=None):
        return subprocess.run(
            ['git', *args], cwd=cwd or self.directory, env=self.env, input=stdin,
            capture_output=True, text=True, check=True,
        ).stdout.strip()

    def seed_origin(self, default='develop', include_all=False, clone_args=()):
        self.git('init', '--bare', f'--initial-branch={default}', self.remote)
        self.git('init', f'--initial-branch={default}', self.seed)
        (self.seed / 'snapshot.txt').write_text(f'{default}\n', encoding='utf-8')
        self.git('add', 'snapshot.txt', cwd=self.seed)
        self.git('commit', '-m', 'Initial commit', cwd=self.seed)
        self.git('push', self.remote, default, cwd=self.seed)
        if include_all:
            self.git('switch', '--orphan', 'main', cwd=self.seed)
            (self.seed / 'snapshot.txt').write_text('main\n', encoding='utf-8')
            self.git('add', 'snapshot.txt', cwd=self.seed)
            self.git('commit', '-m', 'Initial commit', cwd=self.seed)
            self.git('push', self.remote, 'main', cwd=self.seed)
        self.git('clone', *clone_args, self.remote, self.clone)

    def remote_heads(self):
        return self.git('show-ref', '--heads', cwd=self.remote)

    def reconcile(self):
        return subprocess.run(
            [sys.executable, SCRIPT], cwd=self.clone, env=self.env,
            capture_output=True, text=True,
        )

    def assert_success(self):
        result = self.reconcile()
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def assert_stops(self, message):
        before = self.remote_heads()
        result = self.reconcile()
        self.assertEqual(result.returncode, 1)
        self.assertIn(message, result.stderr)
        self.assertEqual(self.remote_heads(), before)

    def test_creates_main_and_can_be_run_again(self):
        self.seed_origin()
        initial = self.git('rev-parse', 'develop', cwd=self.remote)
        self.assertIn('Creating origin/main', self.assert_success())
        self.assertEqual(self.git('rev-parse', 'main', cwd=self.remote), initial)
        self.assertEqual(self.git('rev-parse', 'develop', cwd=self.remote), initial)
        self.assertIn('already share history', self.assert_success())

    def test_creates_develop_when_main_is_the_only_initial_branch(self):
        self.seed_origin(default='main')
        self.assertIn('Creating origin/develop', self.assert_success())
        self.assertEqual(self.git('rev-parse', 'develop', cwd=self.remote),
                         self.git('rev-parse', 'main', cwd=self.remote))

    def test_aligns_unrelated_main_even_in_a_single_branch_clone(self):
        self.seed_origin(include_all=True, clone_args=('--single-branch',))
        initial = self.git('rev-parse', 'develop', cwd=self.remote)
        copied = self.git('rev-parse', 'main', cwd=self.remote)
        self.git('push', self.remote, 'main:refs/heads/copied', cwd=self.seed)
        self.assertEqual(self.git('show', 'main:snapshot.txt', cwd=self.remote), 'main')
        self.assertIn('Aligning origin/main', self.assert_success())
        self.assertEqual(self.git('rev-parse', 'main', cwd=self.remote), initial)
        self.assertEqual(self.git('rev-parse', 'origin/main', cwd=self.clone), initial)
        self.assertEqual(self.git('show', 'main:snapshot.txt', cwd=self.remote), 'develop')
        self.assertEqual(self.git('rev-parse', 'copied', cwd=self.remote), copied)

    def test_leaves_an_existing_local_main_checkout_intact(self):
        self.seed_origin(include_all=True)
        self.git('switch', 'main', cwd=self.clone)
        original = self.git('rev-parse', 'HEAD', cwd=self.clone)
        self.assertIn('Local main still points to its original commit', self.assert_success())
        self.assertEqual(self.git('rev-parse', 'HEAD', cwd=self.clone), original)
        self.assertEqual((self.clone / 'snapshot.txt').read_text(encoding='utf-8'), 'main\n')

    def test_stops_for_a_local_commit_on_another_branch(self):
        self.seed_origin(include_all=True)
        self.git('switch', '-c', 'feature', cwd=self.clone)
        self.git('commit', '--allow-empty', '-m', 'Local work', cwd=self.clone)
        self.git('switch', 'develop', cwd=self.clone)
        self.assert_stops('feature (')

    def test_stops_for_a_commit_in_the_detached_checkout(self):
        self.seed_origin()
        self.git('switch', '--detach', cwd=self.clone)
        self.git('commit', '--allow-empty', '-m', 'Detached work', cwd=self.clone)
        self.assert_stops('HEAD (current checkout)')

    def test_stops_for_a_commit_pushed_after_the_clone(self):
        self.seed_origin(include_all=True)
        self.git('commit', '--allow-empty', '-m', 'Published work', cwd=self.seed)
        self.git('push', self.remote, 'main', cwd=self.seed)
        self.assert_stops('origin/main (')

    def test_stops_for_a_shallow_clone_until_history_is_fetched(self):
        self.seed_origin()
        shallow = self.directory / 'shallow'
        self.git('clone', '--depth=1', self.remote.as_uri(), shallow)
        self.clone = shallow
        self.assert_stops('git fetch --unshallow origin')
        self.git('fetch', '--unshallow', 'origin', cwd=self.clone)
        self.assertIn('Creating origin/main', self.assert_success())

    def test_stops_when_a_remote_feature_branch_has_additional_commits(self):
        self.seed_origin()
        self.git('commit', '--allow-empty', '-m', 'Published work', cwd=self.seed)
        self.git('push', self.remote, 'HEAD:refs/heads/feature', cwd=self.seed)
        self.assert_stops('origin/feature (')

    def test_already_related_branches_with_additional_commits_are_a_noop(self):
        self.seed_origin()
        self.git('push', 'origin', 'develop:main', cwd=self.clone)
        self.git('commit', '--allow-empty', '-m', 'Published work', cwd=self.clone)
        self.git('push', 'origin', 'develop', cwd=self.clone)
        before = self.remote_heads()
        self.assertIn('already share history', self.assert_success())
        self.assertEqual(self.remote_heads(), before)

    def test_reports_server_rejection_without_changing_branches(self):
        self.seed_origin(include_all=True)
        self.git('config', 'receive.denyNonFastForwards', 'true', cwd=self.remote)
        self.assert_stops('non-fast-forward')

    def test_skips_a_local_repository_without_origin(self):
        self.git('init', self.clone)
        self.assertIn('has no origin remote', self.assert_success())

    def setup_checkout(self, origin_url=None, admin='true', authenticated=True, target='setup',
                       secret_state='disabled', codeql_state='not-configured', analyses='no-analysis'):
        # Give real Git a local transport and replace only the URL shown to setup.
        bin_dir = self.directory / 'bin'
        bin_dir.mkdir()
        self.env.update(
            GIT_REAL=Path(shutil.which('git')).as_posix(),
            PATH=f'{bin_dir}{os.pathsep}{self.env["PATH"]}',
            TEST_ADMIN=admin,
            TEST_AUTHENTICATED=str(int(authenticated)),
            TEST_SECRET_STATE=secret_state,
            TEST_CODEQL_STATE=codeql_state,
            TEST_ANALYSES=analyses,
        )
        if origin_url is not None:
            self.env['TEST_ORIGIN_URL'] = origin_url
        (bin_dir / 'git').write_text('''#!/bin/sh
if [ "$*" = 'remote get-url origin' ] && [ -n "${TEST_ORIGIN_URL:-}" ]; then
    printf '%s\\n' "$TEST_ORIGIN_URL"
else
    exec "$GIT_REAL" "$@"
fi
''', encoding='utf-8')
        (bin_dir / 'gh').write_text('''#!/bin/sh
set -eu
test "$GH_HOST" = github.com
case "$*" in
    'auth status --hostname github.com') test "$TEST_AUTHENTICATED" = 1 ;;
    'api repos/example/demo --jq .permissions.admin // false') printf '%s\\n' "$TEST_ADMIN" ;;
    'api repos/example/demo/rulesets --jq '*) ;;
    'api --method POST repos/example/demo/rulesets --input -')
        test "$(git rev-parse origin/main)" = "$(git rev-parse origin/develop)"
        cat >> github-writes
        ;;
    'api --method PATCH repos/example/demo -F delete_branch_on_merge=true')
        printf '%s\\n' true > github-auto-delete
        ;;
    'api repos/example/demo --jq if '*) printf '%s\\n' "$TEST_SECRET_STATE" ;;
    'api --method PATCH repos/example/demo --input -')
        test -f github-auto-delete
        cat > github-secret-scanning
        ;;
    'api repos/example/demo/code-scanning/default-setup --jq .state')
        if [ "$TEST_CODEQL_STATE" = unavailable ]; then exit 1; fi
        printf '%s\\n' "$TEST_CODEQL_STATE"
        ;;
    'api repos/example/demo/code-scanning/analyses?per_page=1 --jq length')
        case "$TEST_ANALYSES" in
            no-analysis) printf '%s\\n' '{"status":"404","message":"no analysis found"}'; exit 1 ;;
            unavailable) printf '%s\\n' '{"status":"404","message":"Not Found"}'; exit 1 ;;
            *) printf '%s\\n' "$TEST_ANALYSES" ;;
        esac
        ;;
    'api --method PATCH repos/example/demo/code-scanning/default-setup -f state=configured')
        test -f github-auto-delete
        touch github-codeql
        ;;
    *) exit 1 ;;
esac
''', encoding='utf-8')
        for executable in bin_dir.iterdir():
            executable.chmod(0o755)
        shutil.copytree(ROOT / 'eng/scripts', self.clone / 'eng/scripts')
        shutil.copytree(ROOT / '.github/rulesets', self.clone / '.github/rulesets')
        overrides = self.clone / '.github/rulesets/repositories'
        (overrides / 'example').mkdir()
        (overrides / 'mxwlf/dotnet-template').rename(overrides / 'example/demo')
        shutil.copyfile(ROOT / 'Makefile', self.clone / 'Makefile')
        shutil.copyfile(ROOT / 'eng/requirements-dev.txt', self.clone / 'eng/requirements-dev.txt')
        (self.clone / 'venv-stamp').touch()
        return subprocess.run(
            ['make', target, 'VENV_STAMP=venv-stamp',
             'PRE_COMMIT=true', f'PYTHON={sys.executable}', 'REPO=wrong/repo',
             'RULESET=missing', 'GH_HOST=example.org'],
            cwd=self.clone, env=self.env, capture_output=True, text=True, timeout=30,
        )

    def test_setup_reconciles_github_origin_before_applying_its_rulesets(self):
        self.seed_origin(include_all=True)
        result = self.setup_checkout('git@github.com:example/demo.git')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.git('rev-parse', 'main', cwd=self.remote),
                         self.git('rev-parse', 'develop', cwd=self.remote))
        writes = (self.clone / 'github-writes').read_text(encoding='utf-8')
        self.assertIn('"protect-main"', writes)
        self.assertIn('"CodeQL"', writes)
        self.assertIn('"nuget-audit"', writes)
        self.assertIn('"develop-protection"', writes)
        self.assertEqual((self.clone / 'github-auto-delete').read_text(encoding='utf-8').strip(), 'true')
        patch = (self.clone / 'github-secret-scanning').read_text(encoding='utf-8')
        self.assertEqual(patch.strip(), '{"security_and_analysis":{"secret_scanning":{"status":"enabled"}}}')
        self.assertTrue((self.clone / 'github-codeql').exists())

    def test_setup_skips_unavailable_native_scans(self):
        self.seed_origin()
        result = self.setup_checkout(
            'https://github.com/example/demo.git',
            secret_state='unavailable', codeql_state='unavailable',
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Skipping GitHub secret scanning', result.stdout)
        self.assertIn('Skipping CodeQL default setup', result.stdout)
        self.assertTrue((self.clone / 'github-writes').exists())
        self.assertFalse((self.clone / 'github-secret-scanning').exists())
        self.assertFalse((self.clone / 'github-codeql').exists())

    def test_setup_preserves_existing_scanning(self):
        self.seed_origin()
        result = self.setup_checkout(
            'https://github.com/example/demo.git', secret_state='enabled', analyses='1',
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('code scanning analyses already exist', result.stdout)
        self.assertFalse((self.clone / 'github-secret-scanning').exists())
        self.assertFalse((self.clone / 'github-codeql').exists())

    def test_setup_skips_codeql_when_analysis_access_is_unknown(self):
        self.seed_origin()
        result = self.setup_checkout(
            'https://github.com/example/demo.git', secret_state='enabled', analyses='unavailable',
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Could not check for existing code scanning analyses', result.stdout)
        self.assertFalse((self.clone / 'github-codeql').exists())

    def push_dependabot_branch(self):
        branch = 'dependabot/github_actions/routine-a5963559a0'
        self.git('commit', '--allow-empty', '-m', 'Update an action', cwd=self.seed)
        self.git('push', self.remote, f'HEAD:refs/heads/{branch}', cwd=self.seed)
        return branch

    def check_fresh_template_with_dependabot_branch(self, target):
        self.seed_origin()
        branch = self.push_dependabot_branch()
        bot_tip = self.git('rev-parse', branch, cwd=self.remote)

        result = self.setup_checkout('https://github.com/example/demo.git', target=target)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.git('rev-parse', 'main', cwd=self.remote),
                         self.git('rev-parse', 'develop', cwd=self.remote))
        self.assertEqual(self.git('rev-parse', branch, cwd=self.remote), bot_tip)

    def test_init_creates_main_when_dependabot_has_opened_a_pr(self):
        self.check_fresh_template_with_dependabot_branch('init')
        self.assertTrue((self.clone / 'github-writes').exists())

    def test_setup_creates_main_when_dependabot_has_opened_a_pr(self):
        self.check_fresh_template_with_dependabot_branch('setup')
        self.assertTrue((self.clone / 'github-writes').exists())

    def test_dependabot_branch_does_not_relax_checks_for_replacing_main(self):
        self.seed_origin(include_all=True)
        branch = self.push_dependabot_branch()
        self.assert_stops(f'origin/{branch} (')

    def test_setup_skips_rulesets_without_admin_access(self):
        self.seed_origin()
        result = self.setup_checkout('https://github.com/example/demo.git', admin='false')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Skipping rulesets', result.stdout)
        self.assertFalse((self.clone / 'github-writes').exists())

    def test_setup_skips_rulesets_without_github_login(self):
        self.seed_origin()
        result = self.setup_checkout('ssh://git@ssh.github.com:443/example/demo', authenticated=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Skipping rulesets', result.stdout)
        self.assertIn('sign in to GitHub.com', result.stdout)
        self.assertFalse((self.clone / 'github-writes').exists())

    def test_setup_does_not_apply_rulesets_if_reconciliation_fails(self):
        self.seed_origin()
        self.git('commit', '--allow-empty', '-m', 'Local work', cwd=self.clone)
        result = self.setup_checkout('ssh://git@github.com/example/demo.git')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Additional commits', result.stderr)
        self.assertFalse((self.clone / 'github-writes').exists())

    def test_setup_ignores_non_github_origin(self):
        self.seed_origin()
        before = self.remote_heads()
        result = self.setup_checkout('https://github.com.example.org/example/demo.git')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.remote_heads(), before)
        self.assertFalse((self.clone / 'github-writes').exists())

    def test_setup_ignores_other_remotes_when_origin_is_missing(self):
        self.git('init', self.clone)
        self.git('remote', 'add', 'upstream', 'https://github.com/example/demo.git', cwd=self.clone)
        result = self.setup_checkout()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.git('config', '--local', '--get', 'include.path', cwd=self.clone),
                         '../.gitconfig')
        self.assertFalse((self.clone / 'github-writes').exists())

    def test_setup_local_leaves_github_origin_untouched(self):
        self.seed_origin()
        before = self.remote_heads()
        result = self.setup_checkout('https://github.com/example/demo.git', target='setup-local')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.remote_heads(), before)
        self.assertFalse((self.clone / 'github-writes').exists())

    def test_init_leaves_non_github_origin_untouched(self):
        self.seed_origin()
        before = self.remote_heads()
        result = self.setup_checkout(target='init')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.remote_heads(), before)
        self.assertFalse((self.clone / 'github-writes').exists())


if __name__ == '__main__':
    unittest.main()
