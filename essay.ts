type Draft = {revision:number, topic:string, kind:"manual"|"synthetic", notes:string}
type Cut = Draft & ({status:"empty"} | {
    status:"approved"|"blocked"|"pending", errors:string[], seconds:number,
    plan:{beat:number,purpose:string,cue:string}[],
    sources:{id:string,locator:string,note:string}[],
    script:{source:string,narration:string}[],
    storyboard:{source:string,start:number,duration:number,shot:string}[]
})
const field = <T extends HTMLElement>(id:string) => document.getElementById(id) as T
const topicInput = field<HTMLInputElement>("topic"), notes = field<HTMLTextAreaElement>("notes")
const kind = field<HTMLSelectElement>("kind"), message = field("status")
const approve = field<HTMLButtonElement>("approve"), download = field<HTMLAnchorElement>("download")
const save = field<HTMLButtonElement>("save"), sample = field<HTMLButtonElement>("sample")
const main = document.querySelector("main")!
let revision = 0
type Assist = {enabled:boolean, attempt:number, remaining:number, beat:number|null, preview:string|null}
const mode = field("mode"), options = field("options"), proposal = field("proposal")
const beat = field<HTMLSelectElement>("beat"), suggest = field<HTMLButtonElement>("suggest")
const applyButton = field<HTMLButtonElement>("apply")
let generation = 0
let attempt = 0
function resetAssist(){
    generation++
    options.hidden = proposal.hidden = true
    mode.textContent = "Manual mode · Save a passing, unapproved draft for local suggestions."
}
async function assistance(send=false){
    const token = ++generation
    options.hidden = proposal.hidden = true
    mode.textContent = send ? "Waiting for local editor…" : "Checking local settings…"
    const path = "/api/essay/"+revision+"/assist"
    try {
        let warning = ""
        if(send){
            const response = await fetch(path+"/"+beat.value,{method:"POST"})
            if(!response.ok) warning = (await response.json()).detail+" Manual editing remains available. "
        }
        const response = await fetch(path)
        if(!response.ok) throw Error()
        const state:Assist = await response.json()
        if(token !== generation) return
        attempt = state.attempt
        mode.textContent = warning + (state.enabled ?
            "Local editor · "+state.remaining+" attempts left for this revision." :
            "Manual mode · Local editor off. See README for offline setup.")
        options.hidden = !state.enabled || !state.remaining
        if(state.preview){
            field("preview").textContent = "Proposed commentary for S"+state.beat+" · "+state.preview
            proposal.hidden = false
        }
    } catch {
        if(token === generation) mode.textContent="Local assistance unavailable. Continue manually or reload."
    }
}
function dirty(){
    resetAssist()
    download.hidden = approve.disabled = true
    message.textContent = "Unsaved changes · Save to rebuild the cut."
    main.replaceChildren()
}
function panel(title:string, lines:string[]){
    const box = document.createElement("section")
    const h = document.createElement("h2")
    h.textContent = title
    box.append(h)
    for(const line of lines){
        const p = document.createElement("p")
        p.textContent = line
        box.append(p)
    }
    main.append(box)
}
function render(c:Cut){
    dirty()
    revision = c.revision
    topicInput.value = c.topic
    notes.value = c.notes
    kind.value = c.kind
    if(c.status === "empty"){
        message.textContent = "Start with your own notes or load the synthetic example."
        return
    }
    message.textContent = ["Revision "+revision+" · "+c.status+" · ~"+c.seconds+" seconds",...c.errors].join("\n")
    approve.disabled = c.status !== "pending"
    download.hidden = c.status !== "approved"
    download.href = "/api/essay/"+revision+"/export"
    if(c.status === "blocked") return
    if(c.status==="pending"){
        beat.replaceChildren(...c.sources.map((x,i)=>new Option(x.id+" · "+x.note.slice(0,40),String(i+1))))
        void assistance()
    }
    panel("Editorial plan", c.plan.map(x=>x.beat+" · "+x.purpose+" — "+x.cue))
    panel("Source ledger", c.sources.map(x=>x.id+" · "+x.locator+" — "+x.note))
    panel("Voiceover", c.script.map(x=>"["+x.source+"] "+x.narration))
    panel("Storyboard", c.storyboard.map(x=>x.start+"s · "+x.duration+"s ["+x.source+"] "+x.shot))
}
async function request(path="",draft?:Draft){
    resetAssist()
    const controls = [save,sample,notes,topicInput,kind]
    controls.forEach(x=>x.disabled=true)
    approve.disabled=true
    try {
        const response = await fetch("/api/essay"+path, {
            method: draft || path ? "POST":"GET",
            headers:{"Content-Type":"application/json"}, body:JSON.stringify(draft)
        })
        const data = await response.json()
        if(!response.ok) throw Error(typeof data.detail==="string"?data.detail:"Check input limits.")
        render(data)
    } catch(error){message.textContent=String(error)+" Reload to refresh the saved cut."}
    finally{controls.forEach(x=>x.disabled=false)}
}
for(const el of [topicInput,notes,kind]) el.oninput=dirty
sample.onclick=()=>{
    if((notes.value || topicInput.value) && !confirm("Replace editor contents with a synthetic example?")) return
    dirty()
    topicInput.value="What changes when a game ends?"
    kind.value="synthetic"
    notes.value=[
        "fixture:scene 1 | The credits rolled in silence. | I expected a celebration. | Hold on the empty chair.",
        "fixture:scene 2 | A new quest appeared. | For once, I let the invitation wait. | Rack focus from the screen to the window.",
        "fixture:scene 3 | The controller stayed on the table. | Maybe the pause was the reward. | Fade out on morning light."
    ].join("\n")
}
save.onclick=()=>request("",{revision,topic:topicInput.value,notes:notes.value,kind:kind.value as Draft["kind"]})
approve.onclick=()=>request("/"+revision+"/approve")
suggest.onclick=()=>void assistance(true)
applyButton.onclick=()=>request("/"+revision+"/apply/"+attempt)
void request()
