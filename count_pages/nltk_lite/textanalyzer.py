# -*- coding: utf-8 -*-
# Sets the encoding to utf-8 to avoid problems with æøå
# NB: division must be imported -- averageWordsPerSentence is a ratio of two
# ints and would be floored under Python 2 (calibre 3.x) without it.
from __future__ import unicode_literals, division, absolute_import, print_function

import re

try:
    from . import syllables_en
except ImportError:
    from calibre_plugins.count_pages.nltk_lite import syllables_en
try:
    from .regexp import RegexpTokenizer
    from .punkt import tokenizer_from_json
except ImportError:
    from calibre_plugins.count_pages.nltk_lite.regexp import RegexpTokenizer
    from calibre_plugins.count_pages.nltk_lite.punkt import tokenizer_from_json

# The Punkt sentence tokenizer scans with a regexp of the shape \S*[.?!](?=...).
# The engine retries that at every offset and backtracks across the whole
# whitespace-free run each time, so its cost is quadratic in the length of the
# longest run of non-whitespace characters -- even when nothing matches. Real
# prose never has runs this long; base64 blobs, long URLs and scripts without
# word spacing do. Breaking such runs up bounds the work at O(len(text) * CAP).
MAX_UNBROKEN_RUN = 250
_RE_LONG_RUN = re.compile(r'(\S{%d})(?=\S)' % MAX_UNBROKEN_RUN, re.UNICODE)

# A word is treated as belonging to a language the English syllable heuristics
# can handle if it contains at least one ASCII vowel.
_RE_ASCII_VOWEL = re.compile(r'[aeiouyAEIOUY]', re.UNICODE)


class TextAnalyzer(object):

    tokenizer = RegexpTokenizer(r'(?u)\W+|\$[\d\.]+|\S+')
    special_chars = ['.', ',', '!', '?']

    def __init__(self, eng_tokenizer_model):
        '''
        eng_tokenizer_model is the content of nltk_lite/english.json, read out
        of the plugin zip by the caller (the model cannot be opened by path
        because the plugin runs from a zip).
        '''
        self.eng_tokenizer = tokenizer_from_json(eng_tokenizer_model)

    def analyzeText(self, text=''):
        words = self.getWords(text)
        charCount = self.getCharacterCount(words)
        wordCount = len(words)
        sentences = self.getSentences(text)
        sentenceCount = len(sentences)
        syllableCount = self.countSyllables(words)
        complexwordsCount = self.countComplexWords(text, sentences, words)
        # How much of the text the English syllable model can actually see.
        # Used by the caller to decide whether readability scores are meaningful
        # for this book at all -- see statistics.is_readability_supported().
        latinWordCount = sum(1 for w in words if _RE_ASCII_VOWEL.search(w))
        averageWordsPerSentence = wordCount/sentenceCount if sentenceCount else 0
        print('\tResults of NLTK text analysis:')
        print('\t  Number of characters: ' + str(charCount))
        print('\t  Number of words: ' + str(wordCount))
        print('\t  Number of sentences: ' + str(sentenceCount))
        print('\t  Number of syllables: ' + str(syllableCount))
        print('\t  Number of complex words: ' + str(complexwordsCount))
        print('\t  Number of latin-script words: ' + str(latinWordCount))
        print('\t  Average words per sentence: ' + str(averageWordsPerSentence))
        analyzedVars = {}
        analyzedVars['words'] = words
        analyzedVars['charCount'] = float(charCount)
        analyzedVars['wordCount'] = float(wordCount)
        analyzedVars['sentenceCount'] = float(sentenceCount)
        analyzedVars['syllableCount'] = float(syllableCount)
        analyzedVars['complexwordCount'] = float(complexwordsCount)
        analyzedVars['latinWordCount'] = float(latinWordCount)
        analyzedVars['averageWordsPerSentence'] = float(averageWordsPerSentence)
        return analyzedVars

    def getCharacterCount(self, words):
        characters = 0
        for word in words:
            characters += len(word)
        return characters

    def getWords(self, text=''):
        words = self.tokenizer.tokenize(text)
        filtered_words = []
        for word in words:
            if word in self.special_chars:
                continue
            new_word = word.replace(",","").replace(".","")
            new_word = new_word.replace("!","").replace("?","")
            # The \W+ branch of the tokenizer also matches runs of whitespace
            # and runs of punctuation ('  ', ' --- ', '&'). Those are not
            # words: counting them inflates wordCount and charCount and so
            # skews every score derived from them.
            if not any(ch.isalnum() for ch in new_word):
                continue
            filtered_words.append(new_word)
        return filtered_words

    def getSentences(self, text=''):
        return self.eng_tokenizer.tokenize(_RE_LONG_RUN.sub(r'\1 ', text))

    def countSyllables(self, words = []):
        syllableCount = 0
        for word in words:
            syllableCount += syllables_en.count(word)
        return syllableCount

    #This method must be enhanced. At the moment it only
    #considers the number of syllables in a word.
    #This often results in that too many complex words are detected.
    def countComplexWords(self, text='', sentences=[], words=[]):
        if not sentences:
            sentences = self.getSentences(text)
        if not words:
            words = self.getWords(text)
        # Pre-compute the words that open a sentence. The original code walked
        # the whole sentence list for every capitalised candidate, which is
        # O(words x sentences) -- minutes on a full-length novel.
        sentence_starters = set()
        for sentence in sentences:
            leading = sentence.split(None, 1)
            if leading:
                sentence_starters.add(leading[0])
        complexWords = 0
        for word in words:
            if syllables_en.count(word) < 3:
                continue
            #Checking proper nouns. If a word starts with a capital letter
            #and is NOT at the beginning of a sentence we don't add it
            #as a complex word.
            if not word[0].isupper():
                complexWords += 1
            elif word in sentence_starters:
                complexWords += 1
        return complexWords
