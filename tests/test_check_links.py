import io
import shutil
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import gettempdir
from unittest.mock import patch
from uuid import uuid4

from scripts.check_links import main


class CheckLinksTests(unittest.TestCase):
    def check_links(self, files):
        dist = Path(gettempdir()) / f'portfolio-links-{uuid4()}'
        dist.mkdir()
        self.addCleanup(shutil.rmtree, dist)
        for name, content in files.items():
            path = dist / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding='utf-8')
        output = io.StringIO()
        with redirect_stdout(output), patch('socket.socket', side_effect=AssertionError('Network access')):
            result = main([str(dist)])
        return result, output.getvalue().splitlines()

    def test_relative_base_applies_to_assets_documents_and_fragments(self):
        result, output = self.check_links({
            'nested/index.html': '''
                <img src="image.svg"><base target="_blank">
                <base href="../assets/"><base href="/ignored/">
                <a href="page.html#section">Page</a><a href="#directory">Directory</a>
            ''',
            'assets/image.svg': '<svg/>',
            'assets/page.html': '<h1 id="section">Page</h1>',
            'assets/index.html': '<a name="directory">Directory</a>',
        })
        self.assertEqual((result, output), (0, ['check_links: 3 page(s), 0 dead link(s)']))

    def test_broken_targets_use_the_base_even_when_page_relative_targets_exist(self):
        result, output = self.check_links({
            'index.html': '''
                <base href="/assets/page.html"><img src="present.svg">
                <a href="#wrong">Wrong</a><a href="/missing.html">Missing</a>
                <a href="%2e%2e/%2e%2e/outside.html">Outside</a>
                <h1 id="wrong">Index</h1>
            ''',
            'present.svg': '<svg/>',
            'assets/page.html': '<h1 id="section">Page</h1>',
        })
        self.assertEqual(result, 1)
        self.assertEqual(output, [
            'dead link present.svg in index.html',
            'dead link #wrong in index.html',
            'dead link /missing.html in index.html',
            'dead link %2e%2e/%2e%2e/outside.html in index.html',
            'check_links: 2 page(s), 4 dead link(s)',
        ])

    def test_external_base_skips_relative_root_and_fragment_urls(self):
        for base in ('https://example.invalid/path/', '//example.invalid/path/'):
            with self.subTest(base=base):
                result, output = self.check_links({
                    'index.html': f'''
                        <base href="{base}"><base href="/local/">
                        <img src="missing.svg"><a href="/missing.html">Missing</a>
                        <a href="#missing">Fragment</a>
                    ''',
                })
                self.assertEqual((result, output), (0, ['check_links: 1 page(s), 0 dead link(s)']))

    def test_empty_base_counts_and_keeps_literal_delimiters_in_the_document_path(self):
        result, output = self.check_links({
            'hash#percent%.html': '''
                <base href=""><base href="/ignored/">
                <a href="#section">Section</a><h1 id="section">Title</h1>
            ''',
        })
        self.assertEqual((result, output), (0, ['check_links: 1 page(s), 0 dead link(s)']))
