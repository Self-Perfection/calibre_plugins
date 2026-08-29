#!/usr/bin/env python3
"""
Regression tests for the batch/job plumbing in action.py.

Run from anywhere:   python3 .build/tests/test_action_jobs.py

These exist because the plugin's GUI code cannot be imported without calibre,
so a mistake like attaching an attribute whose name collides with calibre's own
BaseJob API compiles cleanly and only fails at runtime, mid-job. Specifically
covered: calibre's BaseJob.run_state is a read-only property, so the batch
bookkeeping must not use that attribute name.
"""
from __future__ import unicode_literals, division, absolute_import, print_function

import io, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))   # count_pages/.build/tests
PLUGIN_DIR = os.path.dirname(os.path.dirname(HERE))  # count_pages
REPO_DIR = os.path.dirname(PLUGIN_DIR)               # repo root, holds common/
sys.path.insert(0, HERE)


def build_importable_copy(tmpdir):
    '''
    Lay the plugin out as calibre_plugins.count_pages, the way the zip does:
    common_*.py copied in from the repo root with their imports rewritten.
    '''
    pkg = os.path.join(tmpdir, 'calibre_plugins')
    dest = os.path.join(pkg, 'count_pages')
    os.makedirs(dest)
    io.open(os.path.join(pkg, '__init__.py'), 'w').close()
    for name in os.listdir(PLUGIN_DIR):
        src = os.path.join(PLUGIN_DIR, name)
        if name.endswith('.py'):
            shutil.copy(src, dest)
        elif name == 'nltk_lite':
            shutil.copytree(src, os.path.join(dest, name))
    for name in os.listdir(os.path.join(REPO_DIR, 'common')):
        if name.startswith('common_') and name.endswith('.py'):
            shutil.copy(os.path.join(REPO_DIR, 'common', name), dest)
    for name in ('common_dialogs.py', 'common_menus.py', 'common_widgets.py'):
        path = os.path.join(dest, name)
        if os.path.exists(path):
            text = io.open(path, encoding='utf-8').read()
            io.open(path, 'w', encoding='utf-8').write(
                text.replace('from common_', 'from calibre_plugins.count_pages.common_'))
    return tmpdir


FAILURES = []


def check(label, condition):
    print('   %-64s %s' % (label, 'PASS' if condition else '*** FAIL ***'))
    if not condition:
        FAILURES.append(label)


class FakeParallelJob(object):
    '''Mimics calibre.utils.ipc.job.BaseJob: run_state is a read-only property.'''
    WAITING, RUNNING, FINISHED = 0, 1, 2

    def __init__(self, result, failed=False):
        self.result = result
        self.failed = failed
        self.tdir = '/tmp/does-not-exist'
        self.details = ''
        self.statistics_cols_map = {'PageCount': '#pages'}

    @property
    def run_state(self):
        return self.FINISHED


def main():
    tmpdir = tempfile.mkdtemp(prefix='count_pages_test_')
    try:
        sys.path.insert(0, build_importable_copy(tmpdir))
        import autostub
        autostub.install()
        from calibre_plugins.count_pages import action
        from calibre_plugins.count_pages.action import CountPagesAction

        def make_action():
            obj = object.__new__(CountPagesAction)
            obj.gui = autostub.Fake()
            obj.pb = None
            return obj

        print('1. calibre-style job rejects the attribute name "run_state"')
        job = FakeParallelJob({})
        try:
            job.run_state = {'remaining': 1}
            check('assigning job.run_state raises', False)
        except AttributeError:
            check('assigning job.run_state raises, as it does in calibre', True)
        check('reading job.run_state yields an int, not a dict',
              isinstance(job.run_state, int))

        print('\n2. the namespaced attribute round-trips')
        state = {'remaining': 1, 'results': {}, 'callback': None}
        job.count_pages_run_state = state
        check('job.count_pages_run_state survives assignment',
              job.count_pages_run_state is state)

        print('\n3. batches are accounted and the callback fires once, merged')
        recorded = []
        action.call_plugin_callback = (
            lambda cb, parent, plugin_results=None: recorded.append(plugin_results))
        state = {'remaining': 2, 'results': {},
                 'callback': {'plugin_name': 'X', 'func_name': 'done'}}
        act = make_action()

        first = FakeParallelJob({1: {'PageCount': 100}})
        first.count_pages_run_state = state
        act._get_statistics_completed(first)
        check('after batch 1 of 2, remaining == 1', state['remaining'] == 1)
        check('after batch 1 of 2, callback has not fired', len(recorded) == 0)

        second = FakeParallelJob({2: {'PageCount': 200}})
        second.count_pages_run_state = state
        act._get_statistics_completed(second)
        check('after batch 2 of 2, remaining == 0', state['remaining'] == 0)
        check('callback fired exactly once', len(recorded) == 1)
        check('callback received both batches merged',
              recorded and recorded[0] == {1: {'PageCount': 100},
                                           2: {'PageCount': 200}})

        print('\n4. a failed batch still releases the callback')
        del recorded[:]
        state = {'remaining': 1, 'results': {},
                 'callback': {'plugin_name': 'X', 'func_name': 'done'}}
        failed = FakeParallelJob(None, failed=True)
        failed.count_pages_run_state = state
        act._get_statistics_completed(failed)
        check('failed batch decremented remaining', state['remaining'] == 0)
        check('failed batch still fired the callback', len(recorded) == 1)

        print('\n5. a job carrying no state of ours is tolerated')
        try:
            act._get_statistics_completed(FakeParallelJob({3: {'PageCount': 5}}))
            check('job without our state does not raise', True)
        except Exception as err:
            check('job without our state does not raise (%r)' % err, False)

        print('\n6. _split_jobs cannot spin forever')
        check('batch_size=3 splits correctly',
              act._split_jobs([1, 2, 3, 4, 5], 3) == [[1, 2, 3], [4, 5]])
        for bad in (0, -1, 'x', None):
            check('batch_size=%r terminates' % bad,
                  len(act._split_jobs([1, 2, 3, 4, 5], bad)) == 1)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    print('\n%s' % ('ALL CHECKS PASSED' if not FAILURES
                    else 'FAILURES: %s' % FAILURES))
    return 1 if FAILURES else 0


if __name__ == '__main__':
    sys.exit(main())
