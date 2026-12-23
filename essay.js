"use strict";
const field = (id) => document.getElementById(id);
const topicInput = field("topic"), notes = field("notes");
const kind = field("kind"), message = field("status");
const approve = field("approve"), download = field("download");
const save = field("save"), sample = field("sample");
const main = document.querySelector("main");
let revision = 0;
function dirty() {
    download.hidden = approve.disabled = true;
    message.textContent = "Unsaved changes · Save to rebuild the cut.";
    main.replaceChildren();
}
function panel(title, lines) {
    const box = document.createElement("section");
    const h = document.createElement("h2");
    h.textContent = title;
    box.append(h);
    for (const line of lines) {
        const p = document.createElement("p");
        p.textContent = line;
        box.append(p);
    }
    main.append(box);
}
function render(c) {
    dirty();
    revision = c.revision;
    topicInput.value = c.topic;
    notes.value = c.notes;
    kind.value = c.kind;
    if (c.status === "empty") {
        message.textContent = "Start with your own notes or load the synthetic example.";
        return;
    }
    message.textContent = ["Revision " + revision + " · " + c.status + " · ~" + c.seconds + " seconds", ...c.errors].join("\n");
    approve.disabled = c.status !== "pending";
    download.hidden = c.status !== "approved";
    download.href = "/api/essay/" + revision + "/export";
    if (c.status === "blocked")
        return;
    panel("Editorial plan", c.plan.map(x => x.beat + " · " + x.purpose + " — " + x.cue));
    panel("Source ledger", c.sources.map(x => x.id + " · " + x.locator + " — " + x.note));
    panel("Voiceover", c.script.map(x => "[" + x.source + "] " + x.narration));
    panel("Storyboard", c.storyboard.map(x => x.start + "s · " + x.duration + "s [" + x.source + "] " + x.shot));
}
async function request(path = "", draft) {
    const controls = [save, sample, notes, topicInput, kind];
    controls.forEach(x => x.disabled = true);
    approve.disabled = true;
    try {
        const response = await fetch("/api/essay" + path, {
            method: draft || path ? "POST" : "GET",
            headers: { "Content-Type": "application/json" }, body: JSON.stringify(draft)
        });
        const data = await response.json();
        if (!response.ok)
            throw Error(typeof data.detail === "string" ? data.detail : "Check input limits.");
        render(data);
    }
    catch (error) {
        message.textContent = String(error);
    }
    finally {
        controls.forEach(x => x.disabled = false);
    }
}
for (const el of [topicInput, notes, kind])
    el.oninput = dirty;
sample.onclick = () => {
    if ((notes.value || topicInput.value) && !confirm("Replace editor contents with a synthetic example?"))
        return;
    dirty();
    topicInput.value = "What changes when a game ends?";
    kind.value = "synthetic";
    notes.value = [
        "fixture:scene 1 | The credits rolled in silence. | I expected a celebration. | Hold on the empty chair.",
        "fixture:scene 2 | A new quest appeared. | For once, I let the invitation wait. | Rack focus from the screen to the window.",
        "fixture:scene 3 | The controller stayed on the table. | Maybe the pause was the reward. | Fade out on morning light."
    ].join("\n");
};
save.onclick = () => request("", { revision, topic: topicInput.value, notes: notes.value, kind: kind.value });
approve.onclick = () => request("/" + revision + "/approve");
void request();
