# ruff: noqa: INP001, S603, S607
"""Build source-only Poll Box archives for tutorial milestones."""

import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TUTORIAL = ROOT / "docs/tutorial"
PROJECT = TUTORIAL / "poll-box"

VUE_STORE = """// Vue §§2–8.
import { defineStore } from 'pinia'

export const useMasterStore = defineStore('master', {
  state: () => ({
    question: '',
    options: [],
    polls: {},
    votedPollIds: [],
  }),
  getters: {
    canCreate: state => Boolean(state.question.trim()) && state.options.length >= 2,
    sortedPolls: state =>
      Object.entries(state.polls).sort(([, a], [, b]) =>
        a.question.localeCompare(b.question),
      ),
  },
  actions: {
    updateOption(index, value) {
      this.options[index] = value

      while (this.options.at(-1) === '') {
        this.options.pop()
      }
    },
    createPoll() {
      if (!this.canCreate) return

      this.polls[crypto.randomUUID()] = {
        question: this.question.trim(),
        options: this.options.map(option => option.trim()).filter(Boolean),
        votes: {},
      }

      this.question = ''
      this.options = []
    },
    submitVote(id, index) {
      if (this.votedPollIds.includes(id)) return

      this.polls[id].votes.local = index
      this.votedPollIds.push(id)
    },
  },
})
"""

VUE_APP = """<script setup lang="ts">
// Vue §1.
import { RouterLink, RouterView } from 'vue-router'
</script>
"""

VUE_STATE_TEST = """test(
  'browser pages have independent state that resets on reload',
  async ({ browser }) => {
  const first = await browser.newPage()
  const second = await browser.newPage()
  await first.goto('/new')
  await second.goto('/')
  await first.getByLabel('Question', { exact: true }).fill('Browser-local poll')
  await first.getByLabel('Option 1', { exact: true }).fill('One')
  await first.getByLabel('Option 2', { exact: true }).fill('Two')
  await first.getByRole('button', { name: 'Create poll' }).click()
  await expect(first.locator('main article')).toHaveCount(0)
  await expect(second.locator('main article')).toHaveCount(0)
  await first.getByRole('link', { name: 'Home', exact: true }).click()
  await expect(first.locator('main article')).toHaveCount(1)
  await first.reload()
  await expect(first.locator('main article')).toHaveCount(0)
  await expect(first.getByText('No polls yet.')).toBeVisible()
  },
)
"""


def source_files() -> list[Path]:
    """List tracked and non-ignored source files in the example project."""
    paths = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "--", str(PROJECT)],
        cwd=ROOT,
        text=True,
    ).splitlines()
    return [ROOT / path for path in paths]


def render(path: Path, stage: str) -> bytes | None:
    """Return a source file adjusted for the requested tutorial stage."""
    name = path.relative_to(PROJECT).as_posix()
    if stage != "final" and name in {
        "backend/poll_box/cmd.py",
        "backend/poll_box/db.py",
        "backend/poll_box/migrations.py",
    }:
        return None

    data = path.read_bytes()
    if path.suffix not in {".js", ".json", ".py", ".toml", ".ts", ".vue"}:
        return data

    text = data.decode()
    if name == "pyproject.toml":
        text = text.replace('    "kanta>=0.9.5",\n', "").replace('    "msgspec>=0.22.0",\n', "")
    elif stage == "vue" and name == "frontend/src/stores/master.js":
        text = VUE_STORE
    elif stage == "vue" and name == "frontend/src/App.vue":
        text = VUE_APP + text[text.index("\n<template>") :]
    elif stage == "vue" and name == "frontend/e2e/02-vue.spec.ts":
        text = text[: text.index("test('browser pages share")] + VUE_STATE_TEST
    elif stage == "vue" and name == "backend/poll_box/app.py":
        text = (
            (ROOT / "template/backend/app.py")
            .read_text()
            .replace("PROJECT_TITLE", "Poll Box")
            .replace('with_name("frontend-build")', 'with_name("frontend-build"), spa=True')
        )
    elif stage == "fastapi" and name == "backend/poll_box/app.py":
        text = (PROJECT / "frontend/e2e/fastapi_app.py").read_text()
    elif stage == "fastapi" and name == "frontend/src/components/PollCard.vue":
        text = text.replace('        @click="master.submitVote(id, index)"\n', "        disabled\n")
    return text.encode()


def build_codebases() -> None:
    """Write complete source archives for Vue, FastAPI and the final app."""
    for stage in ("vue", "fastapi", "final"):
        output = TUTORIAL / f"poll-box-{stage}.zip"
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in source_files():
                data = render(path, stage)
                if data is not None:
                    name = Path("poll-box") / path.relative_to(PROJECT)
                    info = zipfile.ZipInfo(str(name), date_time=(2026, 1, 1, 0, 0, 0))
                    info.compress_type = zipfile.ZIP_DEFLATED
                    info.external_attr = 0o100644 << 16
                    archive.writestr(info, data)
