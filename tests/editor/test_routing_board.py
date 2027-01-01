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
  if (location.search === '?shape') {
    const [branch, finish] = id('cards').children
    const shape = card => getComputedStyle(card).clipPath.startsWith('polygon(')
    const before = [shape(branch), shape(finish)]
    id('routes').querySelector('button').click()
    document.title = [...before, shape(branch)].join('|')
    return
  }
  document.title = [id('routes').querySelector('input').value, id('routes').querySelector('select').value,
                    id('flow').children.length, id('modules').querySelector('textarea').value,
                    id('timeout_seconds').value].join('|')
})
</script>
"""


ARRANGE_FIXTURE: Final = b"""
<script>
window.fetch = async path => ({ok:true, json:async () => path === '/location' ?
  {saved:'folder:local'} : {root:'local', items:[], external:[], state:'offline'}})
window.addEventListener('error', e => { document.title = e.message })
window.addEventListener('load', () => {
  const steps = [
    {id:'ask', script:'print(1)', routes:{yes:'left', no:'right', skip:'done', stop:'END'}},
    {id:'right', instruction:'Second path', next_step:'done'},
    {id:'done', instruction:'Finish', next_step:'END'},
    {id:'left', script:'print(2)', routes:{ok:'done', retry:'ask'}}
  ]
  if (location.search === '?stacked') steps[0].routes = {no:'right', yes:'left', skip:'done', stop:'END'}
  openSkill({mode:'edit', name:'Arrange', description:'', snap:true, steps,
             layout:steps.map(() => ({x:0,y:0}))}, 1)
  const before = JSON.stringify(definition())
  id('arrange').click()
  if (location.search === '?stacked') {
    const upper = layoutData().layout[1]
    board.position(1, {x:upper.x + 44, y:upper.y})
  }
  const [ask, right, done, left] = layoutData().layout
  if (location.search === '?trace' || location.search === '?reduced') {
    const reduced = location.search === '?reduced'
    const media = window.matchMedia.bind(window)
    window.matchMedia = q => q.includes('prefers-reduced-motion') ? {matches:reduced} : media(q)
    const click = i => id('cards').children[i].click()
    const traced = () => Array.from(id('flow').children, g => Number(g.classList.contains('traced'))).join('')
    const animations = () => id('flow').getAnimations({subtree:true})
    click(2)
    const join = traced()
    if (reduced) {
      document.title = [join, animations().length].join('|')
      return
    }
    const first = animations()
    const timing = first.map(a => a.effect.getTiming())
    const period = timing[0].duration
    const ordered = timing[0].delay-timing[3].delay === period/2 && timing[1].delay === timing[0].delay
    const continuous = first.every(animation => {
      const line = animation.effect.target
      const spacing = getComputedStyle(line).strokeDasharray.split(',').map(parseFloat).reduce((a,b) => a+b)
      function offset(time) {
        animation.pause()
        animation.currentTime = time
        return parseFloat(getComputedStyle(line).strokeDashoffset)
      }
      const start = offset(0), middle = offset(period/2), next = offset(period)
      return spacing > 0 && Math.abs(Math.abs(start-middle)-spacing/2) < .1 &&
             Math.abs(start-next) < .1 && animation.effect.getTiming().iterations === Infinity
    })
    click(2)
    const replay = animations().every(a => !first.includes(a))
    click(0)
    const retry = traced()
    click(3)
    const branch = traced()
    id('details').click()
    document.title = [join,first.length,ordered,continuous,replay,retry,branch,animations().length,traced()].join('|')
    return
  }
  if (location.search === '?move') {
    const paths = () => Array.from(id('flow').children, group => group.firstChild.getAttribute('d'))
    const beforeMove = paths()
    id('cards').children[1].dispatchEvent(new KeyboardEvent('keydown', {key:'ArrowLeft', bubbles:true}))
    const moved = paths()
    const layout = layoutData()
    openSkill({mode:'edit', name:'Arrange', description:'', steps, ...layout}, 1)
    document.title = [layout.layout[1].x < right.x, moved[1] !== beforeMove[1],
                      moved[0] === beforeMove[0], moved[5] === beforeMove[5],
                      JSON.stringify(paths()) === JSON.stringify(moved)].join('|')
    return
  }
  if (location.search) {
    if (location.search === '?straight') {
      id('lines').value = 'straight'
      id('lines').dispatchEvent(new Event('change'))
    }
    const paths = Array.from(id('flow').children, group => group.querySelector('path'))
    const clear = path => {
      for (let i = 1; i < path.getTotalLength(); i += 3) {
        const p = path.getPointAtLength(i)
        if (layoutData().layout.some((card,index) => {
          const dy = Math.abs(p.y-card.y-CARD.height/2)
          const inset = steps[index].routes ? 26*dy/(CARD.height/2) : 0
          return p.x > card.x+inset && p.x < card.x+CARD.width-inset && dy < CARD.height/2
        })) return false
      }
      return true
    }
    const skip = paths[2].getBBox(), retry = paths[5].getBBox()
    if (location.search === '?stacked') {
      document.title = [clear(paths[5]), retry.x === ask.x + CARD.width / 2,
                        retry.x + retry.width > right.x + CARD.width, retry.y < right.y].join('|')
      return
    }
    document.title = [paths.length, paths.every(clear), skip.y + skip.height > right.y + CARD.height,
                      retry.y < left.y, retry.x === ask.x + CARD.width / 2,
                      retry.x + retry.width === left.x + CARD.width / 2].join('|')
    return
  }
  const first = JSON.stringify(layoutData())
  id('arrange').click()
  document.title = [ask.x < left.x, left.x === right.x, left.y + CARD.height < right.y,
                    right.x < done.x, ask.y === done.y, before === JSON.stringify(definition()),
                    first === JSON.stringify(layoutData()), selected].join('|')
})
</script>
"""


LIBRARY_FIXTURE: Final = b"""
<script>
let copies = []
window.fetch = async path => ({ok:true, json:async () => path === '/location' ?
  {saved:'folder:local'} : {root:'local', items:[], external:copies.slice(), state:'offline'}})
window.addEventListener('error', e => { document.title = e.message })
window.addEventListener('load', () => {
  const grid = id('library-items')
  const observer = new MutationObserver(() => {
    if (grid.childElementCount === 1) {
      id('find-skill').value = 'review'
      id('find-skill').dispatchEvent(new Event('input'))
      copies.push('review')
      return
    }
    observer.disconnect()
    const match = grid.querySelector('button:not([hidden]) strong')
    document.title = [id('empty').hidden, id('find-skill').value, id('skill-count').textContent,
                      match?.textContent].join('|')
  })
  observer.observe(grid, {childList:true})
  copies.push('notes')
  window.dispatchEvent(new Event('focus'))
})
</script>
"""


REFRESH_FIXTURE: Final = b"""
<script>
const initial = {id:'demo', mode:'edit', revision:'v1', name:'Review', description:'',
                 steps:[{id:'review',instruction:'Original'}]}
const changed = {...initial, revision:'v2', steps:['Prepare', {id:'review',instruction:'Updated'}]}
window.fetch = async path => ({ok:true, json:async () => {
  if (path === '/location') return {saved:'folder:local'}
  if (path === '/skill/inspect') return structuredClone(changed)
  if (path === '/plan') return {files:[],inputs:[],format:'Guided workflow'}
  return {root:'local',items:[],external:[],state:'offline'}
}})
window.addEventListener('error', e => { document.title = e.message })
window.addEventListener('load', () => {
  openSkill(initial, 0)
  if (location.search === '?fit') {
    board.fit()
    const view = id('world').style.transform
    const position = id('cards').firstChild.style.transform
    setTimeout(() => {
      const [added, original] = id('cards').children
      document.title = [id('instruction').value, view === id('world').style.transform,
                        position === original.style.transform, position !== added.style.transform].join('|')
    }, 1600)
    return
  }
  if (location.search === '?inspector') {
    id('runtime-settings').open = true
    const field = id('instruction')
    field.focus()
    field.setSelectionRange(1, 4)
    setTimeout(() => {
      document.title = [field.value, id('runtime-settings').open, field.selectionStart, field.selectionEnd].join('|')
    }, 1600)
    return
  }
  board.scale(1.25)
  if (location.search === '?dirty') {
    id('instruction').value = 'Local'
    id('instruction').dispatchEvent(new Event('input'))
  }
  setTimeout(() => {
    document.title = [id('instruction').value, selected, board.zoom, id('message').hidden].join('|')
  }, 1600)
})
</script>
"""


class RoutingBoardTests(unittest.TestCase):
    def _section_board(self, scenario: str) -> str:
        fixture = Path(__file__).with_name("section_board.js").read_bytes()
        browser, page = self._page(b"<script>" + fixture + b"</script>")
        return self._open(browser, page, "?" + scenario)

    def test_flat_editor_keeps_both_saved_instruction_forms_without_section_fields(self) -> None:
        # Arrange
        sut = self._section_board

        # Act
        title = sut("flat")

        # Assert
        self.assertEqual(title, "true|true|true")

    def test_reopening_then_ungrouping_keeps_plain_and_object_instructions(self) -> None:
        # Arrange
        sut = self._section_board

        # Act
        title = sut("forms")

        # Assert
        self.assertEqual(title, "true")

    def test_refresh_keeps_the_selected_section_on_the_current_board(self) -> None:
        # Arrange
        sut = self._section_board

        # Act
        title = sut("refresh")

        # Assert
        self.assertEqual(title, "true|true|2|Section 1")

    def test_ungrouping_avoids_manually_positioned_cards_on_the_parent_board(self) -> None:
        # Arrange
        sut = self._section_board

        # Act
        title = sut("ungroup")

        # Assert
        self.assertEqual(title, "400|64|800|64|true|true")

    def test_new_section_reopens_with_its_own_steps_and_no_nested_section_control(self) -> None:
        # Arrange
        sut = self._section_board

        # Act
        title = sut("new")

        # Assert
        self.assertEqual(title, "5|Summary|Use plain language.|true|2|Review it.")

    def test_group_and_ungroup_preserve_all_flat_steps_and_routes(self) -> None:
        # Arrange
        sut = self._section_board

        # Act
        title = sut("group")

        # Assert
        self.assertEqual(title, "2|3|true|4|true")

    def test_parent_projects_all_edges_and_links_open_the_actual_remote_steps(self) -> None:
        # Arrange
        sut = self._section_board

        # Act
        title = sut("cross")

        # Assert
        self.assertEqual(title, "6|Inspect · middle|2|Evidence|proof|Inspect|first|done|true|true")

    def test_opposite_section_links_use_separate_arrows_for_the_retry(self) -> None:
        # Arrange
        sut = self._section_board

        # Act
        title = sut("opposite")

        # Assert
        self.assertEqual(title, "true|true|true")

    def test_file_browser_collapses_sections_and_finds_nested_checks(self) -> None:
        # Arrange
        sut = self._section_board

        # Act
        title = sut("files")

        # Assert
        self.assertEqual(title, "2|Read once|1|scripts/02-check/check-2.py")

    def test_grouping_does_not_change_a_loop_that_starts_on_another_board(self) -> None:
        # Arrange
        sut = self._section_board

        # Act
        title = sut("loop")

        # Assert
        self.assertEqual(title, "From 2 · Notes · Read|2|true")

    def test_stepping_inside_and_moving_cards_retains_both_layouts_and_the_plan(self) -> None:
        # Arrange
        sut = self._section_board

        # Act
        title = sut("move")

        # Assert
        self.assertEqual(title, "true|true|true|true")

    def test_validation_opens_the_hidden_step_and_focuses_its_check(self) -> None:
        # Arrange
        sut = self._section_board

        # Act
        title = sut("validation")

        # Assert
        self.assertEqual(title, "false|1|Step 3: Broken check|verify")

    def _page(self, fixture: bytes) -> tuple[str, Path]:
        browser = next(_browsers(), None)
        self._require_browser(browser)
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        sut = root / "editor.html"
        page = Editor(root).html()
        sut.write_bytes(page.replace(b"</head>", fixture + b"</head>"))
        return str(browser), sut

    def test_route_and_shared_code_survive_reopening(self) -> None:
        # Arrange
        browser, sut = self._page(FIXTURE)

        # Act
        title = self._open(browser, sut)

        # Assert
        self.assertEqual(title, "go|finish|1|x: int = 1|15")

    def test_arrange_stacks_branches_in_route_order_before_the_join(self) -> None:
        # Arrange
        browser, sut = self._page(ARRANGE_FIXTURE)

        # Act
        title = self._open(browser, sut)

        # Assert
        self.assertEqual(title, "true|true|true|true|true|true|true|1")

    def test_click_keeps_incoming_paths_in_motion_until_selection_changes(self) -> None:
        # Arrange
        browser, sut = self._page(ARRANGE_FIXTURE)

        # Act
        title = self._open(browser, sut, "?trace")

        # Assert
        self.assertEqual(title, "111110|5|true|true|true|000001|100000|0|000000")

    def test_reduced_motion_highlights_the_same_paths_without_animation(self) -> None:
        # Arrange
        browser, sut = self._page(ARRANGE_FIXTURE)

        # Act
        title = self._open(browser, sut, "?reduced")

        # Assert
        self.assertEqual(title, "111110|0")

    def test_large_board_separates_overlapping_retries_and_shortcuts(self) -> None:
        # Arrange
        fixture = Path(__file__).with_name("large_board.js").read_bytes()
        browser, sut = self._page(b"<script>" + fixture + b"</script>")

        # Act
        title = self._open(browser, sut)

        # Assert
        self.assertEqual(title, "31|16|6|true|true|true")

    def test_moving_one_branch_preserves_other_routes_even_after_reopening(self) -> None:
        # Arrange
        browser, sut = self._page(ARRANGE_FIXTURE)

        # Act
        title = self._open(browser, sut, "?move")

        # Assert
        self.assertEqual(title, "true|true|true|true|true")

    def test_arrange_keeps_skip_and_retry_lines_outside_cards(self) -> None:
        # Arrange
        browser, sut = self._page(ARRANGE_FIXTURE)

        # Act
        title = self._open(browser, sut, "?links")

        # Assert
        self.assertEqual(title, "6|true|true|true|true|true")

    def test_retry_from_a_lower_branch_clears_the_upper_card_and_returns_to_the_top(self) -> None:
        # Arrange
        browser, sut = self._page(ARRANGE_FIXTURE)

        # Act
        title = self._open(browser, sut, "?stacked")

        # Assert
        self.assertEqual(title, "true|true|true|true")

    def test_straight_lines_separate_retries_from_forward_shortcuts(self) -> None:
        # Arrange
        browser, sut = self._page(ARRANGE_FIXTURE)

        # Act
        title = self._open(browser, sut, "?straight")

        # Assert
        self.assertEqual(title, "6|true|true|true|true|true")

    def test_library_discovers_new_copies_and_preserves_search(self) -> None:
        # Arrange
        browser, sut = self._page(LIBRARY_FIXTURE)

        # Act
        title = self._open(browser, sut)

        # Assert
        self.assertEqual(title, "true|review|1|review")

    def test_only_steps_with_result_routes_have_a_decision_shape(self) -> None:
        # Arrange
        browser, sut = self._page(FIXTURE)

        # Act
        title = self._open(browser, sut, "?shape")

        # Assert
        self.assertEqual(title, "true|false|false")

    def test_external_insertion_keeps_the_fitted_view_and_existing_card_in_place(self) -> None:
        # Arrange
        browser, sut = self._page(REFRESH_FIXTURE)

        # Act
        title = self._open(browser, sut, "?fit")

        # Assert
        self.assertEqual(title, "Updated|true|true|true")

    def test_open_editor_follows_the_selected_step_after_a_remote_reorder(self) -> None:
        # Arrange
        browser, sut = self._page(REFRESH_FIXTURE)

        # Act
        title = self._open(browser, sut)

        # Assert
        self.assertEqual(title, "Updated|1|1.25|true")

    def test_external_edit_preserves_expanded_settings_and_text_selection(self) -> None:
        # Arrange
        browser, sut = self._page(REFRESH_FIXTURE)

        # Act
        title = self._open(browser, sut, "?inspector")

        # Assert
        self.assertEqual(title, "Updated|true|1|4")

    def test_unsaved_edits_survive_an_external_save_with_a_warning(self) -> None:
        # Arrange
        browser, sut = self._page(REFRESH_FIXTURE)

        # Act
        title = self._open(browser, sut, "?dirty")

        # Assert
        self.assertEqual(title, "Local|0|1.25|false")

    def _require_browser(self, browser: Path | None) -> None:
        if browser is None:
            self.skipTest("Requires an installed Edge or Chrome browser.")

    def _open(self, browser: str, page: Path, query: str = "") -> str:
        args = [browser, "--headless", "--dump-dom", "--no-first-run", "--disable-extensions",
                "--disable-background-networking", "--disable-component-update", "--disable-sync",
                "--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND", "--virtual-time-budget=2200",
                f"--user-data-dir={page.parent / 'profile'}", page.as_uri() + query]
        result = subprocess.run(args, cwd=page.parent, capture_output=True, check=True, timeout=25)
        title = re.search(r"<title>(.*?)</title>", result.stdout.decode("utf-8"))
        if title is None:
            self.fail("The browser returned no title.")
        return unescape(title.group(1))
