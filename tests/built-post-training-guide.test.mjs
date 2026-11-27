import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const readBuilt = (path) => readFile(new URL(`../dist/${path}`, import.meta.url), "utf8");
const slug = "llm-post-training-guide";
const algorithms = ["sft", "dpo", "ppo", "grpo", "dapo", "gspo"];

test("the Chinese post-training guide is discoverable and has six navigable algorithm chapters", async () => {
  const html = await readBuilt(`writing/${slug}/index.html`);
  for (const path of ["index.html", "writing/index.html"]) {
    assert.ok((await readBuilt(path)).includes(`/writing/${slug}`), path);
  }
  for (const name of algorithms) {
    const heading = html.match(new RegExp(`<h2 id="([^"]+)">${name.toUpperCase()}[^<]*</h2>`, "u"));
    assert.ok(heading, name);
    assert.ok(html.includes(`href="#${heading[1]}"`), name);
  }
  const blocks = [...html.matchAll(/<pre\b[^>]*>[\s\S]*?<\/pre>/gu)];
  assert.equal(blocks.length, algorithms.length);
  for (const [i, [block]] of blocks.entries()) {
    assert.match(block.replace(/<[^>]+>/gu, ""), /# [^\n]*[\p{Script=Han}]/u, algorithms[i]);
  }
  assert.ok((html.match(/class="katex-display"/gu) ?? []).length >= 14);
  assert.doesNotMatch(html, /class="katex-error"/u);
});

test("each drawing renders and offers an editable Excalidraw source file", async () => {
  const html = await readBuilt(`writing/${slug}/index.html`);
  assert.equal((html.match(/class="diagram-scroll\b/gu) ?? []).length, 7);
  for (const name of ["overview", ...algorithms]) {
    const base = `images/writing/${slug}/${name}`;
    assert.ok(html.includes(`src="/${base}.svg"`), name);
    assert.ok(html.includes(`href="/${base}.excalidraw"`), name);
    for (const suffix of [".svg", "-dark.svg"]) {
      const vector = await readBuilt(`${base}${suffix}`);
      assert.ok(html.includes(`src="/${base}${suffix}"`), name + suffix);
      assert.match(vector, /viewBox="0 0 680 \d+"/u);
      assert.match(vector, /<!-- svg-source:excalidraw -->/u);
    }
    const scene = JSON.parse(await readBuilt(`${base}.excalidraw`));
    assert.equal(scene.type, "excalidraw");
    assert.equal(scene.version, 2);
    assert.match(scene.source, /obsidian-excalidraw-plugin/u);
    const labels = scene.elements.filter((element) => element.type === "text");
    assert.ok(labels.some((label) => label.containerId), name);
    assert.ok(labels.every((label) => label.text === label.originalText), `${name}: unintended label wrapping`);
    assert.ok(labels.every((label) => label.fontSize >= 15 && label.fontSize <= 26), name);
    assert.ok(labels.reduce((count, label) => count + label.text.length, 0) >= 240, `${name}: detailed diagram`);
    const ids = new Set(scene.elements.map(({ id }) => id));
    assert.equal(ids.size, scene.elements.length, name);
    for (const type of ["rectangle", "text", "arrow"]) {
      assert.ok(scene.elements.some((element) => element.type === type), `${name}: ${type}`);
    }
  }
});
