"""HTML rendering helpers for the local LitSpark web workbench."""

from __future__ import annotations

import json
from html import escape

from litspark.core.models import ThreadBundle


def _idea_counts(bundle: ThreadBundle) -> dict[str, int]:
    counts = {"pending": 0, "shortlisted": 0, "rejected": 0}
    for idea in bundle.ideas:
        counts[idea.review_status] = counts.get(idea.review_status, 0) + 1
    return counts


def _idea_display_score(bundle: ThreadBundle, idea) -> float:
    if bundle.tournament:
        for ranking in bundle.tournament.rankings:
            if ranking.idea_id == idea.idea_id:
                return ranking.score
    if idea.critique:
        return idea.critique.score
    return 0.0


def apply_idea_review(bundle: ThreadBundle, idea_id: str, status: str, note: str) -> ThreadBundle:
    updated = bundle.model_copy(deep=True)
    for idea in updated.ideas:
        if idea.idea_id != idea_id:
            continue
        idea.review_status = status if status in {"pending", "shortlisted", "rejected"} else "pending"
        idea.review_note = note.strip()
        if idea.review_status == "pending":
            idea.review_note = ""
        break
    return updated


def render_lab_page(
    *,
    saved_rows,
    current_bundle: ThreadBundle | None,
    current_thread_id: str | None = None,
    active_filter: str = "all",
) -> str:
    payload = current_bundle.model_dump() if current_bundle else None
    serialized = escape(json.dumps(payload, ensure_ascii=False)) if payload else "null"
    thread_list = _render_thread_list(saved_rows, current_thread_id)
    ingest_panel = _render_ingest_panel()
    workspace = _render_workspace(current_bundle, active_filter)
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>LitSpark Lab</title>
    <link rel="stylesheet" href="/lab/static/lab.css">
  </head>
  <body>
    <div class="shell">
      <aside class="sidebar">
        {_render_top_nav("lab")}
        <div class="brand">
          <div class="brand-kicker">Evidence-first research agent</div>
          <h1>LitSpark Lab</h1>
          <p>Read papers, rank ideas, and screen candidates without leaving the bundle.</p>
        </div>
        {ingest_panel}
        <section class="panel threads">
          <div class="panel-header">
            <h2>Saved Threads</h2>
            <span>{len(saved_rows)}</span>
          </div>
          {thread_list}
        </section>
      </aside>
      <main class="workspace">
        {workspace}
      </main>
    </div>
    <script id="bundle-data" type="application/json">{serialized}</script>
    <script>
      async function createBundle(kind) {{
        const form = document.querySelector(`[data-create-form="${{kind}}"]`);
        if (!form) return;
        const payload = Object.fromEntries(new FormData(form).entries());
        const response = await fetch(`/lab/api/create/${{kind}}`, {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify(payload),
        }});
        if (!response.ok) {{
          const text = await response.text();
          alert(text || 'Failed to create thread');
          return;
        }}
        const body = await response.json();
        window.location.href = body.url;
      }}

      async function reviewIdea(threadId, ideaId, status) {{
        const noteInput = document.querySelector(`[data-note-for="${{ideaId}}"]`);
        const payload = {{
          status,
          review_note: noteInput ? noteInput.value : '',
        }};
        const response = await fetch(`/lab/api/ideas/${{threadId}}/${{ideaId}}/review`, {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify(payload),
        }});
        if (!response.ok) {{
          const text = await response.text();
          alert(text || 'Failed to update review');
          return;
        }}
        window.location.reload();
      }}

      function setFilter(status) {{
        document.querySelectorAll('[data-idea-card]').forEach((card) => {{
          const cardStatus = card.getAttribute('data-status');
          const visible = status === 'all' || cardStatus === status;
          card.style.display = visible ? '' : 'none';
        }});
        document.querySelectorAll('[data-filter-button]').forEach((button) => {{
          button.dataset.active = button.dataset.filterButton === status ? 'true' : 'false';
        }});
      }}

      setFilter('{escape(active_filter)}');
    </script>
  </body>
</html>"""


def render_settings_page(*, settings: dict[str, str], status: dict[str, str | bool], message: str = "") -> str:
    saved_notice = f'<div class="flash success">{escape(message)}</div>' if message else ""
    key_status = "present" if status.get("has_key") else "missing"
    configured = "configured" if status.get("configured") else "heuristic fallback"
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>LitSpark Settings</title>
    <link rel="stylesheet" href="/lab/static/lab.css">
  </head>
  <body>
    <div class="settings-shell">
      {_render_top_nav("settings")}
      <section class="settings-hero panel">
        <p class="eyebrow">Provider settings</p>
        <h1>Configure Anthropic-compatible access once.</h1>
        <p>Environment variables still win. Saved settings are used when env vars are absent.</p>
      </section>
      {saved_notice}
      <section class="settings-grid">
        <section class="panel">
          <div class="panel-header"><h2>Status</h2><span>{escape(configured)}</span></div>
          <div class="status-stack">
            <div class="status-row"><span>Source</span><strong>{escape(str(status.get('source', 'unknown')))}</strong></div>
            <div class="status-row"><span>Base URL</span><strong>{escape(str(status.get('base_url', '')) or '-')}</strong></div>
            <div class="status-row"><span>Model</span><strong>{escape(str(status.get('model', '')) or '-')}</strong></div>
            <div class="status-row"><span>API key</span><strong>{escape(key_status)}</strong></div>
          </div>
        </section>
        <section class="panel">
          <div class="panel-header"><h2>Saved values</h2><span>Persistent</span></div>
          <form class="settings-form" onsubmit="event.preventDefault(); saveSettings(this);">
            <label>Anthropic Base URL</label>
            <input name="anthropic_base_url" value="{escape(settings.get('anthropic_base_url', ''))}" placeholder="https://your-endpoint.example">
            <label>Anthropic API Key</label>
            <input name="anthropic_api_key" value="{escape(settings.get('anthropic_api_key', ''))}" placeholder="sk-ant-..." type="password">
            <label>LitSpark Anthropic Model</label>
            <input name="anthropic_model" value="{escape(settings.get('anthropic_model', 'claude-sonnet-4-5'))}" placeholder="claude-sonnet-4-5">
            <div class="settings-actions">
              <button type="submit">Save Settings</button>
              <a class="ghost-link" href="/lab">Back to Lab</a>
            </div>
          </form>
        </section>
      </section>
    </div>
    <script>
      async function saveSettings(form) {{
        const payload = Object.fromEntries(new FormData(form).entries());
        const response = await fetch('/lab/api/settings', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify(payload),
        }});
        if (!response.ok) {{
          const text = await response.text();
          alert(text || 'Failed to save settings');
          return;
        }}
        window.location.href = '/lab/settings?message=Settings%20saved';
      }}
    </script>
  </body>
</html>"""


def _render_top_nav(active: str) -> str:
    lab_active = "active" if active == "lab" else ""
    settings_active = "active" if active == "settings" else ""
    return f"""
<nav class="top-nav">
  <a class="nav-link {lab_active}" href="/lab">Lab</a>
  <a class="nav-link {settings_active}" href="/lab/settings">Settings</a>
</nav>"""


def _render_ingest_panel() -> str:
    return """
<section class="panel ingest">
  <div class="panel-header">
    <h2>New Thread</h2>
    <span>Local lab</span>
  </div>
  <div class="form-stack">
    <form class="ingest-form" data-create-form="text" onsubmit="event.preventDefault(); createBundle('text');">
      <h3>Text</h3>
      <input name="topic" placeholder="Research topic" required>
      <input name="title" placeholder="Source title" required>
      <textarea name="text" placeholder="Paste notes or source text" required></textarea>
      <button type="submit">Create From Text</button>
    </form>
    <form class="ingest-form compact" data-create-form="doi" onsubmit="event.preventDefault(); createBundle('doi');">
      <h3>DOI</h3>
      <input name="topic" placeholder="Research topic" required>
      <input name="doi" placeholder="10.1000/example" required>
      <button type="submit">Fetch DOI</button>
    </form>
    <form class="ingest-form compact" data-create-form="arxiv" onsubmit="event.preventDefault(); createBundle('arxiv');">
      <h3>arXiv</h3>
      <input name="topic" placeholder="Research topic" required>
      <input name="arxiv_id" placeholder="2501.00001" required>
      <button type="submit">Fetch arXiv</button>
    </form>
    <form class="ingest-form compact" data-create-form="pdf" onsubmit="event.preventDefault(); createBundle('pdf');">
      <h3>PDF Path</h3>
      <input name="topic" placeholder="Research topic" required>
      <input name="pdf_path" placeholder="/abs/path/file.pdf" required>
      <button type="submit">Parse PDF</button>
    </form>
  </div>
</section>"""


def _render_thread_list(saved_rows, current_thread_id: str | None) -> str:
    if not saved_rows:
        return '<div class="empty">No saved threads yet.</div>'
    items = []
    for row in saved_rows:
        active = "active" if row["thread_id"] == current_thread_id else ""
        items.append(
            f"""
<a class="thread-row {active}" href="/lab?thread_id={escape(str(row['thread_id']))}">
  <div class="thread-topic">{escape(str(row['topic']))}</div>
  <div class="thread-paper">{escape(str(row['paper_title']))}</div>
  <div class="thread-meta">{escape(str(row['source_kind']))} · {escape(str(row['created_at']))}</div>
</a>"""
        )
    return "\n".join(items)


def _render_workspace(bundle: ThreadBundle | None, active_filter: str) -> str:
    if bundle is None:
        return """
<section class="hero">
  <div class="hero-card">
    <p class="eyebrow">Local research cockpit</p>
    <h2>Start a thread from text, DOI, arXiv, or PDF.</h2>
    <p>The lab will extract evidence, generate revised ideas, rank them in a tournament, and let you shortlist the winners.</p>
  </div>
</section>"""

    counts = _idea_counts(bundle)
    winner = next((idea for idea in bundle.ideas if bundle.tournament and idea.idea_id == bundle.tournament.winner_idea_id), None)
    filter_bar = f"""
<div class="filter-bar">
  <button data-filter-button="all" onclick="setFilter('all')">All ({len(bundle.ideas)})</button>
  <button data-filter-button="pending" onclick="setFilter('pending')">Pending ({counts['pending']})</button>
  <button data-filter-button="shortlisted" onclick="setFilter('shortlisted')">Shortlisted ({counts['shortlisted']})</button>
  <button data-filter-button="rejected" onclick="setFilter('rejected')">Rejected ({counts['rejected']})</button>
</div>"""

    return f"""
<section class="workspace-grid">
  {_render_summary_card(bundle, winner)}
  {_render_tournament_card(bundle)}
  <section class="panel evidence-panel">
    <div class="panel-header"><h2>Evidence Cards</h2><span>{len(bundle.evidence_cards)}</span></div>
    <div class="evidence-grid">
      {_render_evidence_cards(bundle)}
    </div>
  </section>
  <section class="panel ideas-panel">
    <div class="panel-header"><h2>Idea Screening</h2><span>{len(bundle.ideas)} candidates</span></div>
    {filter_bar}
    <div class="idea-grid">
      {_render_idea_cards(bundle)}
    </div>
  </section>
</section>"""


def _render_summary_card(bundle: ThreadBundle, winner) -> str:
    winner_title = escape(winner.title) if winner else "No winner yet"
    source_url = f'<a href="{escape(bundle.paper.source_url)}" target="_blank" rel="noreferrer">Open source</a>' if bundle.paper.source_url else "<span>No source URL</span>"
    return f"""
<section class="panel summary-panel">
  <p class="eyebrow">Current thread</p>
  <h2>{escape(bundle.thread.topic)}</h2>
  <div class="summary-meta">
    <span>{escape(bundle.paper.title)}</span>
    <span>{escape(bundle.paper.source_kind)}</span>
    <span>{len(bundle.paper.segments)} segments</span>
  </div>
  <p class="abstract">{escape(bundle.paper.abstract or 'No abstract available.')}</p>
  <div class="winner-chip">Winner: {winner_title}</div>
  <div class="summary-footer">{source_url}</div>
</section>"""


def _render_tournament_card(bundle: ThreadBundle) -> str:
    if not bundle.tournament:
        return """
<section class="panel tournament-panel">
  <div class="panel-header"><h2>Tournament</h2></div>
  <div class="empty">No tournament data.</div>
</section>"""
    rows = []
    ideas_by_id = {idea.idea_id: idea for idea in bundle.ideas}
    for ranking in bundle.tournament.rankings:
        idea = ideas_by_id.get(ranking.idea_id)
        rows.append(
            f"""
<div class="tournament-row">
  <div class="rank-pill">#{ranking.rank}</div>
  <div class="tournament-main">
    <div class="tournament-title">{escape(idea.title if idea else ranking.idea_id)}</div>
    <div class="tournament-rationale">{escape(ranking.rationale)}</div>
  </div>
  <div class="tournament-score">{ranking.score:.1f}</div>
</div>"""
        )
    return f"""
<section class="panel tournament-panel">
  <div class="panel-header"><h2>Pairwise Tournament</h2><span>{len(bundle.tournament.rankings)} ranked</span></div>
  <p class="tournament-summary">{escape(bundle.tournament.summary)}</p>
  <div class="tournament-list">
    {''.join(rows)}
  </div>
</section>"""


def _render_evidence_cards(bundle: ThreadBundle) -> str:
    cards = []
    for card in bundle.evidence_cards:
        citation = card.citations[0] if card.citations else None
        cards.append(
            f"""
<article class="evidence-card">
  <div class="evidence-kind">{escape(card.kind)}</div>
  <h3>{escape(card.summary)}</h3>
  <div class="evidence-meta">{escape(citation.section if citation else 'unknown')} · {escape(str(citation.page) if citation and citation.page else '-')}</div>
  <p>{escape(citation.quote if citation else '')}</p>
</article>"""
        )
    return "".join(cards)


def _render_idea_cards(bundle: ThreadBundle) -> str:
    cards = []
    for idea in bundle.ideas:
        score = _idea_display_score(bundle, idea)
        cards.append(
            f"""
<article class="idea-card" data-idea-card data-status="{escape(idea.review_status)}">
  <div class="idea-topline">
    <span class="status-pill status-{escape(idea.review_status)}">{escape(idea.review_status)}</span>
    <span class="score-pill">{score:.1f}</span>
  </div>
  <h3>{escape(idea.title)}</h3>
  <p class="idea-hypothesis">{escape(idea.hypothesis)}</p>
  <p class="idea-support">Support: {escape(', '.join(idea.supporting_evidence_ids) or '-')}</p>
  <p class="idea-revision">{escape(idea.critique.revision_note if idea.critique else '')}</p>
  <textarea data-note-for="{escape(idea.idea_id)}" placeholder="Screening note">{escape(idea.review_note)}</textarea>
  <div class="idea-actions">
    <button class="ghost" onclick="reviewIdea('{escape(bundle.thread.thread_id)}', '{escape(idea.idea_id)}', 'shortlisted')">Shortlist</button>
    <button class="ghost danger" onclick="reviewIdea('{escape(bundle.thread.thread_id)}', '{escape(idea.idea_id)}', 'rejected')">Reject</button>
    <button class="ghost muted" onclick="reviewIdea('{escape(bundle.thread.thread_id)}', '{escape(idea.idea_id)}', 'pending')">Reset</button>
  </div>
</article>"""
        )
    return "".join(cards)
