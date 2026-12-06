import { useState } from "react";

const SAMPLE_QUESTION = 'The Dutch-Belgian television series that "House of Anubis" was based on first aired in what year?';

const strategies = {
  fixed_top_3: {
    label: "Fixed Top-3", count: 3,
    answer: 'The Dutch-Belgian television series "Het Huis Anubis" first aired in 2009.',
    chunks: [
      { title: "House of Anubis", rank: 1, text: 'A mystery television series developed for Nickelodeon based on the Dutch-Belgian television series "Het Huis Anubis".' },
      { title: "House of Anubis", rank: 2, text: "The series was created by Hans Bourlon and Gert Verhulst and premiered on Nickelodeon on 1 January 2011." },
      { title: "House of Anubis", rank: 3, text: "The show aired from 1 January 2011 to 17 June 2013." },
    ],
    pilot: { em: 0, f1: 0, context_tokens: 129, latency_sec: 28.774 },
  },
  fixed_top_8: {
    label: "Fixed Top-8", count: 8,
    answer: 'The Dutch-Belgian television series "House of Anubis" first aired in 2009.',
    chunks: [
      { title: "House of Anubis", rank: 1, text: 'A mystery television series developed for Nickelodeon based on the Dutch-Belgian television series "Het Huis Anubis".' },
      { title: "Het Huis Anubis", rank: 5, text: "A Belgian-Dutch children's television drama created by Studio 100 and Nickelodeon." },
      { title: "Das Haus Anubis", rank: 7, text: "Another English remake called House of Anubis aired in 2011." },
    ],
    pilot: { em: 0, f1: 0, context_tokens: 319, latency_sec: 60.874 },
  },
  adaptive: {
    label: "Adaptive utility selection", count: 7,
    answer: 'The Dutch-Belgian television series "House of Anubis" first aired in 2009.',
    chunks: [
      { title: "House of Anubis", rank: 1, text: 'A mystery television series developed for Nickelodeon based on the Dutch-Belgian television series "Het Huis Anubis".' },
      { title: "House of Anubis", rank: 2, text: "The series was created by Hans Bourlon and Gert Verhulst and premiered on Nickelodeon on 1 January 2011." },
      { title: "Het Huis Anubis", rank: 5, text: "A Belgian-Dutch children's television drama created by Studio 100 and Nickelodeon." },
    ],
    pilot: { em: 0, f1: 0, context_tokens: 298, latency_sec: 46.576 },
  },
};

const evaluation75 = [
  { condition: "Fixed Top-3", EM: 0.013333, F1: 0.143434, avg_context_tokens: 127.42667, avg_latency_sec: 1.11308 },
  { condition: "Fixed Top-8", EM: 0.026667, F1: 0.16861, avg_context_tokens: 335.01333, avg_latency_sec: 1.27994 },
  { condition: "Adaptive", EM: 0.013333, F1: 0.16084, avg_context_tokens: 298.61333, avg_latency_sec: 1.20185 },
];

function percent(value) { return `${(value * 100).toFixed(1)}%`; }

export function App() {
  const [question, setQuestion] = useState(SAMPLE_QUESTION);
  const [draft, setDraft] = useState("");
  const [active, setActive] = useState("adaptive");
  const [liveResult, setLiveResult] = useState(null);
  const [fiveBatch, setFiveBatch] = useState(null);
  const [selectedQueryId, setSelectedQueryId] = useState("");
  const [notice, setNotice] = useState("");
  const [running, setRunning] = useState(false);
  const isRecordedSample = question === SAMPLE_QUESTION;
  const currentResult = liveResult?.question === question ? liveResult : (isRecordedSample ? { question, gold_answer: "2006", strategies } : null);
  const mode = currentResult?.strategies?.[active];
  const modeLabel = strategies[active].label;
  const evidence = mode?.selected_chunks?.slice(0, 3) ?? mode?.chunks?.slice(0, 3) ?? [];
  const selectedCount = mode?.selected_count ?? mode?.count ?? 0;
  const tokenCount = mode?.context_tokens ?? mode?.pilot?.context_tokens;
  const latency = mode?.latency_sec ?? mode?.pilot?.latency_sec;
  const goldAnswer = currentResult?.gold_answer ?? null;

  async function runComparison(event) {
    event?.preventDefault();
    const query = draft.trim() || question.trim();
    if (!query) { setNotice("Enter a question first."); return; }
    setRunning(true);
    setNotice("Sending this question to the Colab GPU…");
    try {
      const response = await fetch("/compare", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: query }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
      setQuestion(query);
      setDraft("");
      setLiveResult(data);
      setSelectedQueryId("");
      setActive("adaptive");
      setNotice(data.gold_answer
        ? `Comparison complete. Gold answer: ${data.gold_answer}. EM/F1 are available for this held-out question.`
        : "Comparison complete. This custom question has no gold label, so EM/F1 are not scored.");
    } catch (error) {
      setNotice(`GPU comparison is not connected. Start the Colab demo cell, then open its demo URL. ${error.message}`);
    } finally {
      setRunning(false);
    }
  }

  async function runFive() {
    setRunning(true);
    setNotice("Running five held-out questions through the same GPU model… this can take a minute.");
    try {
      const response = await fetch("/evaluate-five", { method: "POST" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
      setFiveBatch(data);
      const first = data.examples[0];
      setQuestion(first.question);
      setDraft("");
      setLiveResult(first);
      setSelectedQueryId(first.query_id);
      setActive("adaptive");
      setNotice("Five-question comparison is ready. Choose any question below to inspect its answers and evidence.");
    } catch (error) {
      setNotice(`Five-example GPU run is not connected. Start the Colab demo cell, then open its demo URL. ${error.message}`);
    } finally {
      setRunning(false);
    }
  }

  function chooseFive(queryId) {
    const item = fiveBatch?.examples.find((entry) => entry.query_id === queryId);
    if (!item) return;
    setQuestion(item.question);
    setDraft("");
    setLiveResult(item);
    setSelectedQueryId(queryId);
    setActive("adaptive");
    setNotice(`Showing one of five held-out questions. Gold answer: ${item.gold_answer}.`);
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span>Context</span><b>Lab</b><small>RAG RESEARCH DEMO</small></div>
        <div className="nav-caption">WORKSPACE</div>
        <button className="nav-item selected">Ask & compare</button>
        <button className="nav-item" onClick={() => document.getElementById("evaluation")?.scrollIntoView({ behavior: "smooth" })}>Evaluation</button>
        <button className="nav-item" onClick={() => document.getElementById("method")?.scrollIntoView({ behavior: "smooth" })}>How it works</button>
        <div className="sidebar-note"><span className="status-dot" /> Experiment ready <small>HotpotQA · 500 examples</small></div>
      </aside>

      <main className="main-area">
        <header className="topbar"><div><span>Research demo</span><span className="crumb">/</span><strong>Context selection</strong></div><span className="model-tag">Same generator · three strategies</span></header>
        <div className="content-grid">
          <section className="conversation">
            <div className="heading-row"><div><p className="eyebrow">ADAPTIVE UTILITY-AWARE RAG</p><h1>Ask across evidence</h1><p className="subhead">Ask your own question or compare a five-question evaluation.</p></div><div className="dataset-pill"><strong>HotpotQA</strong><span>500-example corpus</span></div></div>

            <div className="chat-area">
              <div className="user-message"><span className="message-label">QUESTION {liveResult?.question === question ? <span>· GPU RUN</span> : <span>· RECORDED EXAMPLE</span>}</span><textarea value={question} readOnly aria-label="Current question" rows="2" /></div>

              <div className="assistant-row"><div className="assistant-mark">C</div><div className="assistant-content">
                <div className="strategy-tabs" role="tablist" aria-label="Context selection strategies">
                  {Object.entries(strategies).map(([key, item]) => <button key={key} role="tab" aria-selected={active === key} className={active === key ? "strategy-tab active" : "strategy-tab"} onClick={() => setActive(key)}><span>{item.label}</span><small>{currentResult?.strategies?.[key]?.selected_count ?? item.count} evidence passages</small></button>)}
                </div>
                {fiveBatch && <div className="five-picker"><label htmlFor="five-query-picker">5-question evaluation</label><select id="five-query-picker" value={selectedQueryId} onChange={(event) => chooseFive(event.target.value)}>{fiveBatch.examples.map((item, index) => <option key={item.query_id} value={item.query_id}>Example {index + 1} · {item.question}</option>)}</select></div>}
                {mode ? <article className="answer-card">
                  <div className="answer-overline"><span>ANSWER · {modeLabel}</span><span className="pilot-tag">{currentResult === liveResult ? "Colab GPU" : "Saved CPU pilot"}</span></div>
                  <h2>{mode.answer}</h2>
                  <div className="answer-grade"><strong>Exact match</strong><span>{mode.em == null ? "Not scored" : `${mode.em ? "1" : "0"} / 1`}</span><i>·</i><strong>Answer F1</strong><span>{mode.f1 == null ? "Not scored" : mode.f1.toFixed(2)}</span></div>
                  <div className="evidence-heading"><strong>Evidence preview</strong><span>Showing {evidence.length} of {selectedCount} selected · {currentResult.candidate_count ?? 15} retrieved</span></div>
                  <div className="evidence-list">{evidence.map((chunk) => <div className="evidence-item" key={`${chunk.chunk_id ?? chunk.rank}-${chunk.title}`}><span className="rank-chip">{chunk.rank}</span><div><strong>{chunk.title}</strong><p>{chunk.text}</p></div><span className="evidence-source">Utility {chunk.utility == null ? "—" : chunk.utility.toFixed(2)}</span></div>)}</div>
                  <div className="answer-foot"><span>{goldAnswer ? <>Gold answer: <b>{goldAnswer}</b></> : "Custom question · no reference answer available"}</span><span>Source: HotpotQA</span></div>
                </article> : <article className="answer-card empty-answer"><p className="eyebrow">READY FOR A NEW QUESTION</p><h2>Ask about the indexed evidence.</h2><p>Run the comparison on the Colab GPU to retrieve 15 candidates, score their utility, and generate answers under all three strategies.</p></article>}
                {mode && <div className="pilot-stats"><div><span>Context tokens</span><strong>{tokenCount}</strong></div><div><span>Generation latency</span><strong>{latency?.toFixed(2)}s</strong></div><div><span>{goldAnswer ? "Answer F1" : "Answer scoring"}</span><strong>{goldAnswer ? (mode.f1 ?? 0).toFixed(2) : "N/A"}</strong></div></div>}
              </div></div>

              <form className="composer" onSubmit={runComparison}><label htmlFor="question-input">Ask a custom question</label><input id="question-input" value={draft} onChange={(event) => setDraft(event.target.value)} placeholder="Type a question about your indexed HotpotQA evidence…" /><button type="submit" disabled={running}>{running ? "Working…" : "Run comparison"}</button></form>
              <div className="demo-actions"><button className="secondary-button" onClick={runFive} disabled={running}>{running ? "Running on Colab GPU…" : "Run 5 held-out examples"}</button><span>One generator · three context strategies · 15 passages per question</span></div>
              {notice && <p className="notice" role="status">{notice}</p>}
              <p className="honesty-note">Custom questions are answered from the 500-example HotpotQA corpus. New questions have no gold label, so EM/F1 are shown as not scored.</p>
            </div>
          </section>

          <aside className="results-panel" id="evaluation">
            <div className="panel-heading"><div><p className="eyebrow">BATCH EVALUATION</p><h2>Quality & efficiency</h2></div><span className="sample-count">n=75</span></div>
            <p className="panel-caption">Saved Colab GPU run · mean scores on the held-out set.</p>
            <MetricTable rows={evaluation75} />
            <div className="tradeoff"><p className="eyebrow">THE TRADE-OFF</p><strong>11% fewer context tokens</strong><p>Adaptive used 299 tokens on average vs 335 for Top-8. Its F1 was slightly lower: 0.161 vs 0.169.</p></div>
            <div className="mini-bars" aria-label="Context tokens comparison"><div className="bars-title">Average context size <span>lower is more efficient</span></div>{evaluation75.map((row) => <div key={row.condition} className="bar-row"><span>{row.condition}</span><div className="bar-track"><i className={`bar ${row.condition === "Adaptive" ? "adaptive-bar" : ""}`} style={{ width: `${(row.avg_context_tokens / 335.01333) * 100}%` }} /></div><b>{Math.round(row.avg_context_tokens)}</b></div>)}</div>
            {fiveBatch && <div className="five-summary"><div className="five-summary-heading"><strong>Live five-question run</strong><span>n=5</span></div><MetricTable rows={fiveBatch.summary} /></div>}
            <div className="scope-note"><strong>How to read this</strong><p>The table shows the saved 75-question Colab GPU evaluation. Live custom runs appear in the chat; five-question scores are shown separately when run.</p></div>
          </aside>
        </div>

        <section className="method-strip" id="method"><div><p className="eyebrow">WHAT MAKES IT ADAPTIVE?</p><h2>Rank candidates by predicted usefulness, then choose context at the score gap.</h2></div><div className="method-steps"><span><b>15</b> retrieved candidates</span><i>→</i><span><b>6 features</b> score utility</span><i>→</i><span><b>Gap + buffer</b> selects context</span></div><p className="method-foot">One generator is held constant. Only the amount and selection of evidence changes.</p></section>
        <footer>Adaptive Utility-Aware Context Selection for Retrieval-Augmented LLMs <span>Engineering Design & Innovation · TY B.Tech CS-AI</span></footer>
      </main>
    </div>
  );
}

function MetricTable({ rows }) {
  return <div className="metric-table" role="table" aria-label="Evaluation results">
    <div className="metric-head" role="row"><span>Strategy</span><span>F1 ↑</span><span>Tokens ↓</span><span>Latency ↓</span></div>
    {rows.map((row) => <div key={row.condition} role="row" className={`metric-row ${row.condition === "Adaptive" || row.condition === "adaptive" ? "metric-adaptive" : ""}`}><strong>{row.condition.replaceAll("_", " ")}</strong><span>{row.F1.toFixed(3)}</span><span>{Math.round(row.avg_context_tokens)}</span><span>{row.avg_latency_sec.toFixed(2)}s</span></div>)}
    <div className="metric-foot"><span>Exact Match</span>{rows.map((row) => <span key={row.condition}>{percent(row.EM)}</span>)}</div>
  </div>;
}
