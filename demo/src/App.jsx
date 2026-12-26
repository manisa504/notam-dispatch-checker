import { useEffect, useRef, useState } from "react";
import cases from "./cases.json";

const LEVELS = { critical: "Critical", undecided: "Undecided", major: "Major", advice: "Advice" };
const FIELDS = { airport: "airport", item: "runway, taxiway or airport", status: "status", operation: "operation", section: "section", doubt: "reason for doubt" };
const REASONS = { "the affected operation is uncertain": "The model limited one operation, and the keyword rules did not find the same one." };
const clock = (time) => time.slice(11);
const span = (n) => (n.end ? `${clock(n.start)} to ${clock(n.end)} UTC` : `from ${clock(n.start)} UTC, no end time`);
const words = (list) => list.toLowerCase().split(",").join(" and ");
const unique = (list) => [...new Set(list)];

function NoticeText({ notice, marked }) {
  return (
    <p className="notice-text">
      {notice.parts.map((part, i) => (marked && part.field
        ? <mark key={i} className={`mark-${part.field}`} title={FIELDS[part.field]}>{part.text}</mark>
        : <span key={i}>{part.text}</span>))}
    </p>
  );
}

function Fields({ records }) {
  const { item_type: type, status, airport } = records[0];
  const limits = unique(records.map((r) => r.restriction));
  const section = type === "taxiway" ? limits[0].split("; ")[1] : null;
  const rows = [["airport", "Airport", airport]];
  if (type !== "airport") rows.push(["item", type === "runway" ? "Runway" : "Taxiway", records.map((r) => r.item_id).join(", ")]);
  rows.push(["status", "Status", status]);
  if (section) rows.push(["section", "Section", section.replace(" - ", " to ")]);
  if (type !== "taxiway" && status === "restricted") {
    rows.push(["operation", "Applies to", limits.length === 1 ? words(limits[0]) : records.map((r) => `${r.item_id}: ${words(r.restriction)}`).join("; ")]);
  }
  return <dl>{rows.map(([field, name, value]) => <div key={field}><dt className={`mark-${field}`}>{name}</dt><dd>{value}</dd></div>)}</dl>;
}

function Item({ item, notice, open, onOpen, choice, onChoose }) {
  const id = `detail-${item.key}`;
  const settled = notice.choices?.[choice];
  const decide = useRef(null);
  const before = useRef(choice);
  // The pressed button disappears after a decision, so the focus moves to the first button that replaces it.
  useEffect(() => {
    if (notice.choices && before.current !== choice) decide.current.querySelector("button").focus();
    before.current = choice;
  }, [choice, notice]);
  return (
    <li className={`item ${item.level}${open ? " open" : ""}`}>
      <button type="button" className="item-head" aria-expanded={open} aria-controls={id} onClick={onOpen}>
        <span className="level">{LEVELS[item.level]}</span>
        <span className="sentence">{item.sentence}</span>
        <span className="key">{item.key}</span>
      </button>
      <div id={id} className="detail" hidden={!open}>
        <div className="inline-source"><h3>Original notice</h3><NoticeText notice={notice} marked /></div>
        <h3>{settled ? "Fields after your decision" : "Fields that the model extracted"}</h3>
        <Fields records={settled ? settled.records : notice.records} />
        {notice.known_error && <p className="error"><strong>Known error.</strong> {notice.known_error}</p>}
        {notice.choices && (
          <div className="decide" ref={decide}>
            {settled
              ? <><p>You decided: {settled.label.toLowerCase()}. This is the matcher result for that decision.</p>
                  <button type="button" onClick={() => onChoose(null)}>Undo the decision</button></>
              : <><p><strong>Why it waits for you.</strong> {notice.reasons.map((r) => REASONS[r] ?? r).join(" ")}</p>
                  <p>Read the original text. How is this runway limited?</p>
                  <div className="choices">{Object.entries(notice.choices).map(([name, c]) => (
                    <button type="button" key={name} onClick={() => onChoose(name)}>{c.label}</button>))}</div></>}
          </div>
        )}
      </div>
    </li>
  );
}

function Flight({ flight }) {
  const [choice, setChoice] = useState(null);
  const waiting = flight.notices.find((n) => n.choices);
  const briefing = choice ? waiting.choices[choice].briefing : flight.briefing;
  const [selected, setSelected] = useState((flight.briefing.find((i) => i.level === "undecided") ?? flight.briefing[0]).key);
  const notice = (key) => flight.notices.find((n) => n.key === key);
  const undecided = briefing.filter((i) => i.level === "undecided").length;
  const hidden = flight.notices.filter((n) => n.hidden_because).length;
  return (
    <>
      <ol className="route" aria-label={`Route of ${flight.name}`}>
        {flight.stops.map((s) => (
          <li key={s.role}>
            <span className="role">{s.role}</span>
            <strong>{s.airport}</strong>
            <span>{clock(s.time)} UTC, runway {s.runway}</span>
            {s.taxiways.length > 0 && <span>taxiways {s.taxiways.join(", ")}</span>}
          </li>
        ))}
      </ol>
      <div className="columns">
        <section className="briefing" aria-labelledby="briefing-title">
          <h2 id="briefing-title">Briefing</h2>
          <p className="count" role="status">
            {briefing.length} of {flight.notices.length} notices affect this flight. {undecided ? `${undecided} waits for your decision.` : "None waits for a decision."}
          </p>
          <ol className="items">
            {briefing.map((item) => (
              <Item key={item.key} item={item} notice={notice(item.key)} open={selected === item.key} choice={choice} onChoose={setChoice}
                onOpen={() => setSelected(selected === item.key ? null : item.key)} />
            ))}
          </ol>
        </section>
        <section className="raw" aria-labelledby="raw-title">
          <h2 id="raw-title">Original notices</h2>
          <p className="count">Select an item in the briefing to mark the words behind it. {hidden > 0 && `${hidden} notice${hidden > 1 ? "s are" : " is"} left out of the briefing.`}</p>
          <ul>
            {flight.notices.map((n) => (
              <li key={n.key} className={n.key === selected ? "source selected" : "source"} data-key={n.key}>
                <span className="meta"><span>{n.key}</span><span>{span(n)}</span></span>
                <NoticeText notice={n} marked={n.key === selected} />
                {n.hidden_because && <p className="why">Left out. {n.hidden_because}</p>}
              </li>
            ))}
          </ul>
        </section>
      </div>
    </>
  );
}

export default function App() {
  const [index, setIndex] = useState(0);
  return (
    <>
      <aside className="banner" aria-label="About this demo">Demo with invented flights, notices and times. The airports are real. This is a research demo and not an operational aviation tool.</aside>
      <header>
        <h1>NOTAM Dispatch Checker</h1>
        <p>Pick a flight. The briefing shows only the notices that affect it, most serious first.</p>
        <nav aria-label="Flights">
          {cases.flights.map((f, i) => (
            <button type="button" key={f.id} aria-pressed={i === index} onClick={() => setIndex(i)}>
              <strong>{f.name}</strong><span>{f.stops[0].airport} to {f.stops[1].airport}</span>
            </button>
          ))}
        </nav>
      </header>
      <main>{cases.flights.map((f, i) => <div key={f.id} hidden={i !== index}>{i === index && <Flight flight={f} />}</div>)}</main>
      <footer>
        <h2>What you are looking at</h2>
        <p>Claude Haiku 4.5 on Amazon Bedrock read these notices on 2026-12-25, and this page shows its stored answers. Python code then checked the answers, matched them to the flight and wrote each sentence. The matcher result for each decision was also computed before. The page calls no model and sends nothing.</p>
        <p>Plain code finds the marked words. The model does not say which words it used.</p>
        <p>The fields do not keep exceptions such as a permission rule, so always read the original notice. The start and end times are invented, because the source dataset has none.</p>
      </footer>
    </>
  );
}
