#!/usr/bin/env python
'''
Dev-only tool. Converts the NLTK 2.0.2 english.pickle that this plugin used to
ship into nltk_lite/english.json, which is what the plugin now loads.

The plugin no longer contains a pickle.loads() call, so a tampered model file
can no longer execute code when a book is analysed. Run this only if you need
to regenerate the model from an upstream NLTK pickle:

    python .build/punkt_pickle_to_json.py path/to/english.pickle nltk_lite/english.json

It lives under .build/ so that it is not included in the plugin zip.
'''
from __future__ import unicode_literals, division, absolute_import, print_function

import collections, json, os, sys


def convert(pickle_path, json_path):
    # The pickle names classes as calibre_plugins.count_pages.nltk_lite.punkt.*,
    # so the plugin folder's parent must be importable as calibre_plugins.
    import pickle
    with open(pickle_path, 'rb') as f:
        tokenizer = pickle.loads(f.read())
    params = tokenizer._params

    data = collections.OrderedDict()
    data['_comment'] = ('Punkt sentence-tokenizer parameters for English, converted from the '
                        'NLTK 2.0.2 english.pickle shipped with this plugin. Plain JSON so that '
                        'loading the model does not require pickle deserialisation.')
    data['abbrev_types'] = sorted(params.abbrev_types)
    data['collocations'] = sorted([list(c) for c in params.collocations])
    data['sent_starters'] = sorted(params.sent_starters)
    data['ortho_context'] = collections.OrderedDict(sorted(params.ortho_context.items()))

    with open(json_path, 'w') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    print('Wrote %s (%d bytes)' % (json_path, os.path.getsize(json_path)))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    convert(sys.argv[1], sys.argv[2])
