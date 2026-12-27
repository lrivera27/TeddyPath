"""Exercise the packaged board offline in a disposable installed browser."""
from html import unescape
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from typing import Final
import unittest

from teddypath.editor import Editor
from teddypath.editor.browser import _browsers


FIXTURE: Final = b"""
<script>
window.fetch = async path => ({ok:true, json:async () => path === '/location' ?
  {saved:'folder:local'} : {root:'local', items:[], external:[], state:'offline'}})
window.addEventListener('error', e => { document.title = e.message })
window.addEventListener('load', () => {
  openSkill({mode:'edit', name:'Route', description:'', steps:[
    {script:'print(1)', modules:{common:'x: int = 1'}, timeout_seconds:15},
    {instruction:'Finish', id:'finish'}
  ]}, 0)
  id('add-route').click()
  const key = id('routes').querySelector('input')
  key.value = 'go'
  key.dispatchEvent(new Event('input'))
  const target = id('routes').querySelector('select')
  target.value = 'finish'
  target.dispatchEvent(new Event('change'))
  const saved = definition()
  openSkill({...saved, mode:'edit'}, 0)
  document.title = [id('routes').querySelector('input').value, id('routes').querySelector('select').value,
                    id('flow').children.length, id('modules').querySelector('textarea').value,
                    id('timeout_seconds').value].join('|')
})
</script>
"""


class RoutingBoardTests(unittest.TestCase):
    def test_route_and_shared_code_survive_reopening(self) -> None:
        # Arrange
        browser = next(_browsers(), None)
        self._require_browser(browser)
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        sut = root / "editor.html"
        page = Editor(root).html()
        sut.write_bytes(page.replace(b"</head>", FIXTURE + b"</head>"))

        # Act
        title = self._open(str(browser), sut)

        # Assert
        self.assertEqual(title, "go|finish|1|x: int = 1|15")

    def _require_browser(self, browser: Path | None) -> None:
        if browser is None:
            self.skipTest("Requires an installed Edge or Chrome browser.")

    def _open(self, browser: str, page: Path) -> str:
        args = [browser, "--headless", "--dump-dom", "--no-first-run", "--disable-extensions",
                "--disable-background-networking", "--disable-component-update", "--disable-sync",
                "--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND",
                f"--user-data-dir={page.parent / 'profile'}", page.as_uri()]
        result = subprocess.run(args, cwd=page.parent, capture_output=True, check=True, timeout=25)
        title = re.search(r"<title>(.*?)</title>", result.stdout.decode("utf-8"))
        if title is None:
            self.fail("The browser returned no title.")
        return unescape(title.group(1))
