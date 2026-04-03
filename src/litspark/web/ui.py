"""HTML rendering helpers for the LitSpark web workbench."""

from __future__ import annotations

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


def render_dashboard_page(*, saved_rows, provider, recent_bundle: ThreadBundle | None) -> str:
    total_threads = len(saved_rows)
    total_shortlisted = 0
    if recent_bundle:
        total_shortlisted = _idea_counts(recent_bundle)["shortlisted"]
    content = f"""
    <section class="hero dashboard-hero">
      <div class="hero-card">
        <p class="eyebrow">Research pipeline</p>
        <h1>Split the work: collect papers first, review threads second.</h1>
        <p>The lab is now organized as a pipeline instead of one overloaded screen. Start in Papers, then move to Review when you have a thread worth screening.</p>
        <div class="hero-steps">
          <div class="hero-step"><span>1</span><strong>Collect</strong><p>Let the agent search arXiv by topic or add sources manually.</p></div>
          <div class="hero-step"><span>2</span><strong>Build</strong><p>LitSpark extracts evidence, critiques ideas, and runs the tournament.</p></div>
          <div class="hero-step"><span>3</span><strong>Decide</strong><p>Use Review to shortlist, reject, and inspect winner support.</p></div>
        </div>
      </div>
    </section>
    <section class="dashboard-grid">
      <section class="panel overview-panel">
        <div class="panel-header"><h2>Workspace</h2><span>{total_threads} threads</span></div>
        <div class="summary-stats">
          <div class="stat-box"><span class="stat-label">Saved threads</span><strong>{total_threads}</strong></div>
          <div class="stat-box"><span class="stat-label">Provider</span><strong>{escape(str(provider.get("source", "unknown")))}</strong></div>
          <div class="stat-box"><span class="stat-label">Model</span><strong>{escape(str(provider.get("model", "-")))}</strong></div>
        </div>
        <div class="dashboard-links">
          <a class="nav-cta" href="/lab/papers">Open Papers</a>
          <a class="nav-cta secondary" href="/lab/review">Open Review</a>
          <a class="nav-cta secondary" href="/lab/settings">Settings</a>
        </div>
      </section>
      <section class="panel recent-panel">
        <div class="panel-header"><h2>Recent Focus</h2><span>{total_shortlisted} shortlisted</span></div>
        {_render_recent_bundle(recent_bundle)}
      </section>
    </section>
    """
    return _render_page("dashboard", "LitSpark Dashboard", content)


def render_papers_page(
    *,
    saved_rows,
    search_query: str,
    search_results,
    topic_hint: str = "",
    source_filter: str = "all",
    rounds: int = 3,
    include_expansion: bool = True,
    min_score: float = 0.2,
    query_plan: list[str] | None = None,
    recent_sessions=None,
    active_session_id: str = "",
) -> str:
    search_results_html = _render_search_results(search_results, topic_hint or search_query)
    query_plan_html = _render_query_plan(query_plan or [])
    session_list_html = _render_collection_sessions(recent_sessions or [], active_session_id)
    content = f"""
    <section class="page-header panel">
      <p class="eyebrow">Papers</p>
      <h1>Collect papers your way.</h1>
      <p>Use internet-connected discovery to collect candidates from the web, or add papers manually by DOI, arXiv ID, PDF path, or raw notes.</p>
    </section>
    <section class="papers-grid">
      <section class="panel collector-panel">
        <div class="panel-header"><h2>Agent Collect</h2><span>Internet search + expansion</span></div>
        <form class="search-form" data-collection-form onsubmit="event.preventDefault(); startCollectionJob(this);">
          <input name="topic" value="{escape(topic_hint or search_query)}" placeholder="Research topic, e.g. multimodal hallucination" required>
          <input name="query" value="{escape(search_query)}" placeholder="Optional search phrase override">
          <div class="search-grid">
            <select name="source">
              <option value="all" {"selected" if source_filter == "all" else ""}>All sources</option>
              <option value="arxiv" {"selected" if source_filter == "arxiv" else ""}>arXiv only</option>
              <option value="crossref" {"selected" if source_filter == "crossref" else ""}>Crossref only</option>
            </select>
            <input name="rounds" type="number" min="1" max="6" value="{rounds}" placeholder="Rounds">
            <input name="min_score" type="number" min="0" max="1" step="0.05" value="{min_score}" placeholder="Min score">
            <select name="include_expansion">
              <option value="true" {"selected" if include_expansion else ""}>Expand network</option>
              <option value="false" {"selected" if not include_expansion else ""}>No expansion</option>
            </select>
          </div>
          <button type="submit">Run Collection Pipeline</button>
        </form>
        <div class="job-status-panel" data-job-status></div>
        {query_plan_html}
        {search_results_html}
      </section>
      <section class="panel manual-panel">
        <div class="panel-header"><h2>Manual Add</h2><span>Direct import</span></div>
        {_render_manual_intake_panel()}
        <div class="panel-header"><h2>Recent Sessions</h2><span>{len(recent_sessions or [])}</span></div>
        {session_list_html}
      </section>
    </section>
    <section class="panel threads-panel">
      <div class="panel-header"><h2>Saved Threads</h2><span>{len(saved_rows)}</span></div>
      {_render_thread_rows(saved_rows, None, review_links=True)}
    </section>
    """
    return _render_page("papers", "LitSpark Papers", content)


def render_review_page(*, saved_rows, current_bundle: ThreadBundle | None, current_thread_id: str | None, active_filter: str = "all") -> str:
    content = f"""
    <section class="review-layout">
      <aside class="review-sidebar panel">
        <div class="panel-header"><h2>Threads</h2><span>{len(saved_rows)}</span></div>
        {_render_thread_rows(saved_rows, current_thread_id, review_links=True)}
      </aside>
      <section class="review-main">
        {render_workspace_fragment(current_bundle, active_filter)}
      </section>
    </section>
    """
    return _render_page("review", "LitSpark Review", content)


def render_settings_page(*, settings: dict[str, str], status: dict[str, str | bool], message: str = "") -> str:
    saved_notice = f'<div class="flash success">{escape(message)}</div>' if message else ""
    key_status = "present" if status.get("has_key") else "missing"
    configured = "configured" if status.get("configured") else "heuristic fallback"
    content = f"""
    <section class="page-header panel">
      <p class="eyebrow">Settings</p>
      <h1>Configure provider access once.</h1>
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
            <a class="ghost-link" href="/lab/dashboard">Back to Dashboard</a>
          </div>
        </form>
      </section>
    </section>
    """
    return _render_page("settings", "LitSpark Settings", content)


def render_history_page(*, sessions, jobs, saved_rows) -> str:
    content = f"""
    <section class="page-header panel">
      <p class="eyebrow">History</p>
      <h1>Track collection sessions, jobs, and review threads.</h1>
      <p>Reopen previous collection sessions, inspect job outcomes, and retry collection runs without rebuilding everything manually.</p>
    </section>
    <section class="dashboard-grid">
      <section class="panel collector-panel">
        <div class="panel-header"><h2>Collection Sessions</h2><span>{len(sessions)}</span></div>
        {_render_collection_sessions(sessions, "")}
      </section>
      <section class="panel manual-panel">
        <div class="panel-header"><h2>Background Jobs</h2><span>{len(jobs)}</span></div>
        {_render_job_history(jobs)}
      </section>
    </section>
    <section class="panel threads-panel">
      <div class="panel-header"><h2>Saved Review Threads</h2><span>{len(saved_rows)}</span></div>
      {_render_thread_rows(saved_rows, None, review_links=True)}
    </section>
    """
    return _render_page("history", "LitSpark History", content)


def render_workspace_fragment(bundle: ThreadBundle | None, active_filter: str) -> str:
    if bundle is None:
        return """
        <section class="hero review-empty" data-workspace-root>
          <div class="hero-card">
            <p class="eyebrow">Review</p>
            <h2>Open a thread after collection.</h2>
            <p>Collection and review are now separate. Start in Papers, import a source, then come back here to inspect evidence and screen ideas.</p>
          </div>
        </section>
        """

    counts = _idea_counts(bundle)
    winner = next((idea for idea in bundle.ideas if bundle.tournament and idea.idea_id == bundle.tournament.winner_idea_id), None)
    visible_ideas = _ideas_for_filter(bundle, active_filter)
    paper_count = len(bundle.papers or [bundle.paper])
    return f"""
    <section class="review-workspace" data-workspace-root>
      <section class="panel summary-panel">
        <div class="panel-header"><h2>{escape(bundle.thread.topic)}</h2><span>{escape(bundle.paper.source_kind)}</span></div>
        <p class="abstract">{escape(bundle.paper.abstract or 'No abstract available.')}</p>
        <div class="summary-stats">
          <div class="stat-box"><span class="stat-label">Papers</span><strong>{paper_count}</strong></div>
          <div class="stat-box"><span class="stat-label">Evidence</span><strong>{len(bundle.evidence_cards)}</strong></div>
          <div class="stat-box"><span class="stat-label">Ideas</span><strong>{len(bundle.ideas)}</strong></div>
          <div class="stat-box"><span class="stat-label">Shortlisted</span><strong>{counts['shortlisted']}</strong></div>
        </div>
        {_render_paper_list(bundle)}
      </section>
      {_render_winner_focus(bundle, winner)}
      {_render_synthesis_panel(bundle)}
      {_render_tournament_card(bundle)}
      <section class="panel evidence-panel">
        <div class="panel-header"><h2>Evidence</h2><span>{len(bundle.evidence_cards)}</span></div>
        <div class="evidence-grid">
          {_render_evidence_cards(bundle, winner)}
        </div>
      </section>
      <section class="panel ideas-panel">
        <div class="panel-header"><h2>Idea Screening</h2><span>{len(visible_ideas)} visible</span></div>
        {_render_filter_bar(bundle, active_filter)}
        <div class="idea-grid">
          {_render_idea_cards(bundle, active_filter)}
        </div>
      </section>
    </section>
    """


def _render_paper_list(bundle: ThreadBundle) -> str:
    papers = bundle.papers or [bundle.paper]
    if len(papers) <= 1:
        return f'<div class="query-plan"><div class="focus-kicker">Source paper</div><div class="idea-evidence-strip"><span class="support-tag">{escape(papers[0].title)}</span></div></div>'
    tags = "".join(f'<span class="support-tag">{escape(paper.title)}</span>' for paper in papers[:6])
    return f'<div class="query-plan"><div class="focus-kicker">Included papers</div><div class="idea-evidence-strip">{tags}</div></div>'


def _render_synthesis_panel(bundle: ThreadBundle) -> str:
    synthesis = bundle.synthesis
    if synthesis is None:
        return ""
    consensus = _render_synthesis_points("Consensus", synthesis.consensus)
    conflicts = _render_synthesis_points("Conflicts", synthesis.conflicts)
    questions = _render_synthesis_points("Open Questions", synthesis.open_questions)
    rows = []
    for row in synthesis.method_table:
        rows.append(
            f"""
            <tr>
              <td>{escape(row.paper_title)}</td>
              <td>{escape(row.method_signal)}</td>
              <td>{escape(row.result_signal)}</td>
              <td>{escape(row.limitation_signal)}</td>
            </tr>
            """
        )
    return f"""
    <section class="panel tournament-panel synthesis-panel">
      <div class="panel-header"><h2>Cross-Paper Synthesis</h2><span>{len(bundle.papers)} papers</span></div>
      <div class="dashboard-grid synthesis-grid">
        <section class="panel">{consensus}</section>
        <section class="panel">{conflicts}</section>
        <section class="panel">{questions}</section>
      </div>
      <div class="panel-header"><h2>Method Comparison</h2><span>{len(synthesis.method_table)} rows</span></div>
      <div class="comparison-table-wrap">
        <table class="comparison-table">
          <thead>
            <tr><th>Paper</th><th>Method</th><th>Result</th><th>Limitation</th></tr>
          </thead>
          <tbody>
            {"".join(rows)}
          </tbody>
        </table>
      </div>
    </section>
    """


def _render_synthesis_points(title: str, points) -> str:
    if not points:
        return f'<div class="empty">{escape(title)} not available.</div>'
    cards = []
    for point in points:
        cards.append(
            f"""
            <article class="evidence-card">
              <div class="evidence-card-top">
                <div class="evidence-kind">{escape(point.label)}</div>
                <div class="confidence-chip">{len(point.paper_titles)} papers</div>
              </div>
              <p>{escape(point.summary)}</p>
              <div class="idea-evidence-strip">{''.join(f'<span class="support-tag">{escape(item)}</span>' for item in point.paper_titles[:4])}</div>
            </article>
            """
        )
    return f'<div class="panel-header"><h2>{escape(title)}</h2><span>{len(points)}</span></div><div class="evidence-grid">{"".join(cards)}</div>'


def _render_page(active: str, title: str, content: str) -> str:
    scripts = """
    <script>
      async function createBundle(kind, payload) {
        showCreatePipeline(kind);
        const response = await fetch(`/lab/api/create/${kind}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        if (!response.ok) {
          hideCreatePipeline();
          const text = await response.text();
          showToast(text || 'Request failed', 'error');
          return;
        }
        const body = await response.json();
        window.location.href = body.url.replace('/lab?thread_id=', '/lab/review?thread_id=');
      }

      async function startCollectionJob(form) {
        const payload = Object.fromEntries(new FormData(form).entries());
        payload.topic = (payload.topic || '').trim();
        payload.query = (payload.query || payload.topic).trim();
        payload.rounds = Number(payload.rounds || 3);
        payload.per_round = 8;
        payload.min_score = Number(payload.min_score || 0.2);
        payload.include_expansion = payload.include_expansion !== 'false';
        showCreatePipeline('collection');
        const response = await fetch('/lab/api/collect/topic', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        if (!response.ok) {
          hideCreatePipeline();
          const text = await response.text();
          showToast(text || 'Collection job failed to start', 'error');
          return;
        }
        const body = await response.json();
        pollJob(body.job_id, 'collection');
      }

      async function submitCreateForm(kind) {
        const form = document.querySelector(`[data-create-form="${kind}"]`);
        if (!form) return;
        const payload = Object.fromEntries(new FormData(form).entries());
        await createBundle(kind, payload);
      }

      async function importDiscoveryResult(button) {
        const topic = button.getAttribute('data-topic') || button.getAttribute('data-query') || 'research thread';
        const kind = button.getAttribute('data-import-kind');
        const value = button.getAttribute('data-import-value');
        const pdfUrl = button.getAttribute('data-pdf-url') || '';
        if (kind === 'arxiv') {
          await createBundle('arxiv', { topic, arxiv_id: value });
          return;
        }
        if (kind === 'doi') {
          await createBundle('doi', { topic, doi: value });
          return;
        }
        showToast('Unsupported import type', 'error');
      }

      function selectedDiscoveryItems() {
        return Array.from(document.querySelectorAll('[data-discovery-check]:checked')).map((input) => ({
          import_kind: input.getAttribute('data-import-kind') || '',
          import_value: input.getAttribute('data-import-value') || '',
          title: input.getAttribute('data-title') || '',
          source_url: input.getAttribute('data-source-url') || '',
          pdf_url: input.getAttribute('data-pdf-url') || '',
          doi: input.getAttribute('data-doi') || '',
        }));
      }

      async function bulkImportSelected(preferPdf, combineIntoOne=false) {
        const topicInput = document.querySelector('[data-bulk-topic]');
        const topic = topicInput ? topicInput.value.trim() : '';
        const items = selectedDiscoveryItems();
        if (!topic) {
          showToast('Set a thread topic before bulk import', 'error');
          return;
        }
        if (!items.length) {
          showToast('Select at least one candidate', 'error');
          return;
        }
        showCreatePipeline('bulk import');
        const response = await fetch('/lab/api/import/bulk', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ topic, items, prefer_pdf_download: !!preferPdf, combine_into_one: !!combineIntoOne }),
        });
        if (!response.ok) {
          hideCreatePipeline();
          const text = await response.text();
          showToast(text || 'Bulk import failed', 'error');
          return;
        }
        const body = await response.json();
        pollJob(body.job_id, 'bulk-import');
      }

      async function expandCandidate(button) {
        const title = button.getAttribute('data-title') || '';
        const doi = button.getAttribute('data-doi') || '';
        const slot = button.closest('[data-discovery-card]')?.querySelector('[data-expansion-slot]');
        if (!slot) return;
        slot.innerHTML = '<div class="empty">Expanding related works...</div>';
        const response = await fetch('/lab/api/expand/paper', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ doi, title, max_results: 4 }),
        });
        if (!response.ok) {
          slot.innerHTML = '<div class="empty">Expansion failed.</div>';
          return;
        }
        const body = await response.json();
        const sections = [];
        for (const key of ['references', 'related']) {
          const items = body[key] || [];
          if (!items.length) continue;
          const cards = items.map((item) => `
            <article class="expansion-card">
              <div class="paper-result-top">
                <div class="evidence-kind">${item.source_label || 'OpenAlex'}</div>
                <div class="confidence-chip">${(item.published || '').toString().slice(0, 10)}</div>
              </div>
              <h4>${item.title || 'Untitled'}</h4>
              <p>${item.summary || ''}</p>
              <div class="paper-result-actions">
                <button type="button"
                  data-import-kind="${item.import_kind || ''}"
                  data-import-value="${item.import_value || ''}"
                  data-topic="${button.getAttribute('data-topic') || ''}"
                  data-query="${button.getAttribute('data-title') || ''}"
                  data-pdf-url="${item.pdf_url || ''}"
                  onclick="importDiscoveryResult(this)">Import</button>
                <a class="ghost-link" href="${item.source_url || '#'}" target="_blank" rel="noreferrer">Open</a>
              </div>
            </article>`).join('');
          sections.push(`<div class="expansion-group"><div class="expansion-title">${key}</div>${cards}</div>`);
        }
        slot.innerHTML = sections.join('') || '<div class="empty">No expansion results.</div>';
      }

      function updateJobPanel(job) {
        const panel = document.querySelector('[data-job-status]');
        if (!panel) return;
        if (!job) {
          panel.innerHTML = '';
          return;
        }
        const percent = Math.round((job.progress || 0) * 100);
        panel.innerHTML = `
          <div class="job-card status-${job.status}">
            <div class="paper-result-top">
              <div class="evidence-kind">${job.kind}</div>
              <div class="confidence-chip">${percent}%</div>
            </div>
            <strong>${job.message || job.status}</strong>
            <div class="job-progress"><span style="width:${percent}%"></span></div>
            ${job.error ? `<p class="paper-result-reason">${job.error}</p>` : ''}
          </div>`;
      }

      async function pollJob(jobId, kind) {
        let done = false;
        while (!done) {
          const response = await fetch(`/lab/api/jobs/${jobId}`);
          if (!response.ok) {
            hideCreatePipeline();
            updateJobPanel(null);
            showToast('Job polling failed', 'error');
            return;
          }
          const job = await response.json();
          updateJobPanel(job);
          if (job.status === 'completed') {
            hideCreatePipeline();
            if (kind === 'collection' && job.result && job.result.session_id) {
              window.location.href = `/lab/papers?topic=${encodeURIComponent(document.querySelector('[data-collection-form] [name="topic"]').value || '')}&session_id=${encodeURIComponent(job.result.session_id)}`;
              return;
            }
            if (kind === 'bulk-import' && job.result && job.result.first_url) {
              window.location.href = job.result.first_url;
              return;
            }
            showToast(job.message || 'Job completed', 'success');
            return;
          }
          if (job.status === 'failed') {
            hideCreatePipeline();
            showToast(job.error || 'Job failed', 'error');
            return;
          }
          await new Promise((resolve) => setTimeout(resolve, 900));
        }
      }

      async function retryJob(jobId) {
        const response = await fetch(`/lab/api/jobs/${jobId}/retry`, { method: 'POST' });
        if (!response.ok) {
          const text = await response.text();
          showToast(text || 'Retry failed', 'error');
          return;
        }
        const job = await response.json();
        showToast('Retry started', 'success');
        pollJob(job.job_id, job.kind);
      }

      async function reviewIdea(threadId, ideaId, status) {
        const workspace = document.querySelector('[data-workspace-root]');
        if (workspace) workspace.dataset.busy = 'true';
        const noteInput = document.querySelector(`[data-note-for="${ideaId}"]`);
        const payload = {
          status,
          review_note: noteInput ? noteInput.value : '',
        };
        const response = await fetch(`/lab/api/ideas/${threadId}/${ideaId}/review`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        if (!response.ok) {
          const text = await response.text();
          if (workspace) workspace.dataset.busy = 'false';
          showToast(text || 'Failed to update review', 'error');
          return;
        }
        await refreshWorkspace(threadId);
        showToast('Idea review updated', 'success');
      }

      async function refreshWorkspace(threadId) {
        const response = await fetch(`/lab/api/workspace/${threadId}?filter=${encodeURIComponent(window.litsparkFilter || 'all')}`);
        if (!response.ok) {
          const text = await response.text();
          showToast(text || 'Failed to refresh review', 'error');
          return;
        }
        const html = await response.text();
        const workspace = document.querySelector('[data-workspace-root]');
        if (workspace) {
          workspace.outerHTML = html;
        }
        setFilter(window.litsparkFilter || 'all');
      }

      function setFilter(status) {
        window.litsparkFilter = status;
        document.querySelectorAll('[data-idea-card]').forEach((card) => {
          const cardStatus = card.getAttribute('data-status');
          const cardWinner = card.getAttribute('data-winner');
          const visible = status === 'all' || cardStatus === status || (status === 'winner' && cardWinner === 'true');
          card.style.display = visible ? '' : 'none';
        });
        document.querySelectorAll('[data-filter-button]').forEach((button) => {
          button.dataset.active = button.dataset.filterButton === status ? 'true' : 'false';
        });
      }

      function showCreatePipeline(kind) {
        const overlay = document.querySelector('[data-pipeline-overlay]');
        if (!overlay) return;
        overlay.innerHTML = `
          <div class="pipeline-shell">
            <p class="eyebrow">Pipeline running</p>
            <h2>Building your research thread from ${kind}.</h2>
            <p>LitSpark is ingesting the source, extracting evidence, and running idea critique plus tournament ranking.</p>
            <div class="pipeline-steps">
              <div class="pipeline-step active"><span>1</span><strong>Ingest</strong><p>Source read + metadata</p></div>
              <div class="pipeline-step active"><span>2</span><strong>Extract</strong><p>Evidence cards</p></div>
              <div class="pipeline-step active"><span>3</span><strong>Rank</strong><p>Critique and tournament</p></div>
            </div>
            <div class="skeleton-grid">
              <div class="skeleton skeleton-wide"></div>
              <div class="skeleton"></div>
              <div class="skeleton"></div>
              <div class="skeleton skeleton-tall"></div>
            </div>
          </div>`;
          overlay.dataset.open = 'true';
      }

      function hideCreatePipeline() {
        const overlay = document.querySelector('[data-pipeline-overlay]');
        if (overlay) overlay.dataset.open = 'false';
      }

      function showToast(message, kind='success') {
        const toast = document.querySelector('[data-toast]');
        if (!toast) return;
        toast.textContent = message;
        toast.dataset.kind = kind;
        toast.dataset.open = 'true';
        clearTimeout(window.litsparkToastTimer);
        window.litsparkToastTimer = setTimeout(() => {
          toast.dataset.open = 'false';
        }, 2200);
      }

      async function saveSettings(form) {
        const payload = Object.fromEntries(new FormData(form).entries());
        const response = await fetch('/lab/api/settings', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        if (!response.ok) {
          const text = await response.text();
          showToast(text || 'Failed to save settings', 'error');
          return;
        }
        showToast('Settings saved', 'success');
        setTimeout(() => { window.location.href = '/lab/settings?message=Settings%20saved'; }, 400);
      }

      window.litsparkFilter = 'all';
      setFilter(window.litsparkFilter);
    </script>
    """
    return f"""<!doctype html>
    <html lang="en">
      <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>{title}</title>
        <link rel="stylesheet" href="/lab/static/lab.css">
      </head>
      <body>
        <div class="app-shell">
          {_render_top_nav(active)}
          <main class="page-shell">
            {content}
          </main>
        </div>
        <div class="pipeline-overlay" data-pipeline-overlay></div>
        <div class="toast" data-toast data-open="false"></div>
        {scripts}
      </body>
    </html>"""


def _render_top_nav(active: str) -> str:
    tabs = [
        ("dashboard", "/lab/dashboard", "Dashboard"),
        ("papers", "/lab/papers", "Papers"),
        ("review", "/lab/review", "Review"),
        ("history", "/lab/history", "History"),
        ("settings", "/lab/settings", "Settings"),
    ]
    links = []
    for key, href, label in tabs:
        active_class = "active" if key == active else ""
        links.append(f'<a class="nav-link {active_class}" href="{href}">{label}</a>')
    return f'<nav class="top-nav app-nav">{"".join(links)}</nav>'


def _render_recent_bundle(bundle: ThreadBundle | None) -> str:
    if bundle is None:
        return '<div class="empty">No recent thread yet. Start in Papers.</div>'
    winner = next((idea for idea in bundle.ideas if bundle.tournament and idea.idea_id == bundle.tournament.winner_idea_id), None)
    winner_title = winner.title if winner else "No winner yet"
    return f"""
    <div class="focus-card">
      <div class="focus-kicker">Latest thread</div>
      <h3>{escape(bundle.thread.topic)}</h3>
      <p class="focus-hypothesis">{escape(bundle.paper.title)}</p>
      <div class="focus-meta">
        <span>Winner: {escape(winner_title)}</span>
        <span>{len(bundle.evidence_cards)} evidence cards</span>
      </div>
      <a class="nav-cta" href="/lab/review?thread_id={escape(bundle.thread.thread_id)}">Open review</a>
    </div>
    """


def _render_search_results(results, topic_hint: str) -> str:
    if not results:
        return '<div class="empty">Search by topic to let the agent collect candidate papers from the web.</div>'
    cards = []
    topic_value = topic_hint or "research thread"
    cards.append(
        f"""
        <div class="collection-actions">
          <label class="toggle-field select-all-field"><input type="checkbox" onchange="document.querySelectorAll('[data-discovery-check]').forEach((node) => node.checked = this.checked)"> Select all</label>
          <input data-bulk-topic value="{escape(topic_value)}" placeholder="Thread topic for selected items">
          <button type="button" onclick="bulkImportSelected(false)">Bulk Import Metadata</button>
          <button type="button" class="ghost" onclick="bulkImportSelected(true)">Prefer PDF When Available</button>
          <button type="button" class="ghost" onclick="bulkImportSelected(false, true)">Build One Combined Review</button>
        </div>
        """
    )
    for item in results:
        import_kind = str(item.get("import_kind") or "")
        import_value = str(item.get("import_value") or "")
        provider = str(item.get("source_label") or item.get("source") or "Web")
        relevance = float(item.get("relevance_score") or 0.0)
        why_found = str(item.get("why_found") or "")
        doi = str(item.get("doi") or "")
        pdf_url = str(item.get("pdf_url") or "")
        cards.append(
            f"""
            <article class="paper-result-card" data-discovery-card>
              <div class="paper-result-top">
                <label class="result-checkbox">
                  <input
                    type="checkbox"
                    data-discovery-check
                    data-import-kind="{escape(import_kind)}"
                    data-import-value="{escape(import_value)}"
                    data-title="{escape(str(item.get('title') or 'Untitled'))}"
                    data-source-url="{escape(str(item.get('source_url') or ''))}"
                    data-pdf-url="{escape(pdf_url)}"
                    data-doi="{escape(doi)}"
                  >
                  <span class="evidence-kind">{escape(provider)}</span>
                </label>
                <div class="paper-result-side">
                  <div class="confidence-chip">{escape(str(item.get('published') or '')[:10])}</div>
                  <div class="score-pill">{relevance:.2f}</div>
                </div>
              </div>
              <h3>{escape(str(item.get('title') or 'Untitled'))}</h3>
              <p>{escape(str(item.get('summary') or ''))}</p>
              <div class="paper-result-meta">{escape(', '.join(item.get('authors', [])[:4]))}</div>
              <div class="paper-result-submeta">{escape(str(item.get('primary_category') or 'Research paper'))}</div>
              <div class="paper-result-reason">{escape(why_found)}</div>
              <div class="paper-result-actions">
                <button type="button" data-import-kind="{escape(import_kind)}" data-import-value="{escape(import_value)}" data-topic="{escape(topic_value)}" data-query="{escape(topic_hint)}" data-pdf-url="{escape(pdf_url)}" onclick="importDiscoveryResult(this)">Import To Review</button>
                <button type="button" class="ghost" data-title="{escape(str(item.get('title') or ''))}" data-topic="{escape(topic_value)}" data-doi="{escape(doi)}" onclick="expandCandidate(this)">Expand Network</button>
                <a class="ghost-link" href="{escape(str(item.get('source_url') or '#'))}" target="_blank" rel="noreferrer">Open</a>
              </div>
              <div class="expansion-slot" data-expansion-slot></div>
            </article>
            """
        )
    return f'<div class="paper-results">{"".join(cards)}</div>'


def _render_query_plan(queries) -> str:
    if not queries:
        return ""
    cards = []
    for item in queries:
        if isinstance(item, dict):
            query = str(item.get("query", "")).strip()
            source = str(item.get("source", "all")).strip()
            purpose = str(item.get("purpose", "search")).strip()
        else:
            query = str(item).strip()
            source = "all"
            purpose = "search"
        if not query:
            continue
        cards.append(
            f"""
            <article class="expansion-card">
              <div class="paper-result-top">
                <div class="source-badge">{escape(source)}</div>
                <div class="mini-status">{escape(purpose)}</div>
              </div>
              <h4>{escape(query)}</h4>
            </article>
            """
        )
    return f'<div class="query-plan"><div class="focus-kicker">Search plan</div><div class="paper-results">{"".join(cards)}</div></div>'


def _render_collection_sessions(rows, active_session_id: str) -> str:
    if not rows:
        return '<div class="empty">No collection sessions yet.</div>'
    items = []
    for row in rows:
        active = " active" if str(row["session_id"]) == active_session_id else ""
        items.append(
            f"""
            <a class="thread-row{active}" href="/lab/papers?topic={escape(str(row['topic']))}&session_id={escape(str(row['session_id']))}">
              <div class="thread-topic">{escape(str(row['topic']))}</div>
              <div class="thread-paper">{escape(str(row['source']))} · {escape(str(row['rounds']))} rounds</div>
              <div class="thread-meta">{escape(str(row['created_at']))}</div>
            </a>
            """
        )
    return "".join(items)


def _render_job_history(rows) -> str:
    if not rows:
        return '<div class="empty">No background jobs yet.</div>'
    items = []
    for row in rows:
        retry = ""
        if str(row["kind"]) == "collection":
            retry = f'<button type="button" class="ghost" onclick="retryJob(\'{escape(str(row["job_id"]))}\')">Retry</button>'
        items.append(
            f"""
            <article class="paper-result-card">
              <div class="paper-result-top">
                <div class="evidence-kind">{escape(str(row['kind']))}</div>
                <div class="confidence-chip">{escape(str(row['status']))}</div>
              </div>
              <h3>{escape(str(row['message']))}</h3>
              <div class="paper-result-submeta">Updated {escape(str(row['updated_at']))}</div>
              <div class="paper-result-reason">{escape(str(row['error_text'] or 'No error recorded.'))}</div>
              <div class="paper-result-actions">{retry}</div>
            </article>
            """
        )
    return f'<div class="paper-results">{"".join(items)}</div>'


def _render_manual_intake_panel() -> str:
    return """
    <div class="manual-intake">
      <form class="ingest-form" data-create-form="text" onsubmit="event.preventDefault(); submitCreateForm('text');">
        <div class="ingest-header"><h3>Paste Notes</h3><span>Manual source</span></div>
        <input name="topic" placeholder="Review topic" required>
        <input name="title" placeholder="Source title" required>
        <textarea name="text" placeholder="Paste your notes or source text" required></textarea>
        <button type="submit">Create From Text</button>
      </form>
      <div class="manual-grid">
        <form class="ingest-form compact" data-create-form="doi" onsubmit="event.preventDefault(); submitCreateForm('doi');">
          <div class="ingest-header"><h3>DOI</h3><span>Fetch metadata</span></div>
          <input name="topic" placeholder="Review topic" required>
          <input name="doi" placeholder="10.1000/example" required>
          <button type="submit">Import DOI</button>
        </form>
        <form class="ingest-form compact" data-create-form="arxiv" onsubmit="event.preventDefault(); submitCreateForm('arxiv');">
          <div class="ingest-header"><h3>arXiv ID</h3><span>Direct import</span></div>
          <input name="topic" placeholder="Review topic" required>
          <input name="arxiv_id" placeholder="2501.00001" required>
          <button type="submit">Import arXiv</button>
        </form>
        <form class="ingest-form compact" data-create-form="pdf" onsubmit="event.preventDefault(); submitCreateForm('pdf');">
          <div class="ingest-header"><h3>PDF Path</h3><span>Local file</span></div>
          <input name="topic" placeholder="Review topic" required>
          <input name="pdf_path" placeholder="/abs/path/file.pdf" required>
          <button type="submit">Import PDF</button>
        </form>
      </div>
    </div>
    """


def _render_thread_rows(rows, current_thread_id: str | None, review_links: bool = False) -> str:
    if not rows:
        return '<div class="empty threads-empty"><strong>No saved threads yet.</strong><p>Collect papers in Papers, then open them in Review.</p></div>'
    items = []
    for row in rows:
        active = "active" if row["thread_id"] == current_thread_id else ""
        href = f"/lab/review?thread_id={escape(str(row['thread_id']))}" if review_links else "#"
        items.append(
            f"""
            <a class="thread-row {active}" href="{href}">
              <div class="thread-topic">{escape(str(row['topic']))}</div>
              <div class="thread-paper">{escape(str(row['paper_title']))}</div>
              <div class="thread-meta">{escape(str(row['source_kind']))} · {escape(str(row['created_at']))}</div>
            </a>
            """
        )
    return "".join(items)


def _render_filter_bar(bundle: ThreadBundle, active_filter: str) -> str:
    counts = _idea_counts(bundle)
    return f"""
    <div class="filter-bar">
      <button data-filter-button="all" onclick="setFilter('all')">All ({len(bundle.ideas)})</button>
      <button data-filter-button="pending" onclick="setFilter('pending')">Pending ({counts['pending']})</button>
      <button data-filter-button="shortlisted" onclick="setFilter('shortlisted')">Shortlisted ({counts['shortlisted']})</button>
      <button data-filter-button="rejected" onclick="setFilter('rejected')">Rejected ({counts['rejected']})</button>
      <button data-filter-button="winner" onclick="setFilter('winner')">Winner Only</button>
    </div>
    """


def _render_winner_focus(bundle: ThreadBundle, winner) -> str:
    if winner is None:
        return '<section class="panel focus-panel"><div class="empty">No winner available for focused review.</div></section>'
    supporting = ", ".join(winner.supporting_evidence_ids) or "-"
    weaknesses = " | ".join(winner.critique.weaknesses) if winner.critique and winner.critique.weaknesses else "No critique weaknesses recorded."
    score = f"{winner.critique.score:.1f}" if winner.critique else "0.0"
    return f"""
    <section class="panel focus-panel">
      <div class="panel-header"><h2>Winner Focus</h2><span>{escape(winner.review_status)}</span></div>
      <div class="focus-card">
        <div class="focus-kicker">Current best candidate</div>
        <h3>{escape(winner.title)}</h3>
        <p class="focus-hypothesis">{escape(winner.hypothesis)}</p>
        <div class="focus-meta">
          <span>Support IDs: {escape(supporting)}</span>
          <span>Score: {score}</span>
        </div>
        <p class="focus-risk">Watch-outs: {escape(weaknesses)}</p>
      </div>
    </section>
    """


def _render_tournament_card(bundle: ThreadBundle) -> str:
    if not bundle.tournament:
        return '<section class="panel tournament-panel"><div class="empty">No tournament data.</div></section>'
    ideas_by_id = {idea.idea_id: idea for idea in bundle.ideas}
    rows = []
    for ranking in bundle.tournament.rankings:
        idea = ideas_by_id.get(ranking.idea_id)
        status = idea.review_status if idea else "pending"
        rows.append(
            f"""
            <div class="tournament-row tournament-status-{escape(status)}">
              <div class="rank-pill">#{ranking.rank}</div>
              <div class="tournament-main">
                <div class="tournament-title">{escape(idea.title if idea else ranking.idea_id)}</div>
                <div class="tournament-rationale">{escape(ranking.rationale)}</div>
              </div>
              <div class="tournament-side">
                <div class="tournament-score">{ranking.score:.1f}</div>
                <div class="mini-status">{escape(status)}</div>
              </div>
            </div>
            """
        )
    return f"""
    <section class="panel tournament-panel">
      <div class="panel-header"><h2>Pairwise Tournament</h2><span>{len(bundle.tournament.rankings)} ranked</span></div>
      <p class="tournament-summary">{escape(bundle.tournament.summary)}</p>
      <div class="tournament-list">{"".join(rows)}</div>
    </section>
    """


def _render_evidence_cards(bundle: ThreadBundle, winner=None) -> str:
    winner_support = set(winner.supporting_evidence_ids) if winner else set()
    cards = []
    for card in bundle.evidence_cards:
        citation = card.citations[0] if card.citations else None
        highlighted = " highlighted" if card.card_id in winner_support else ""
        cards.append(
            f"""
            <article class="evidence-card{highlighted}">
              <div class="evidence-card-top">
                <div class="evidence-kind">{escape(card.kind)}</div>
                <div class="confidence-chip">{card.confidence:.2f}</div>
              </div>
              <h3>{escape(card.summary)}</h3>
              <div class="evidence-meta">{escape(citation.section if citation else 'unknown')} · {escape(str(citation.page) if citation and citation.page else '-')}</div>
              <p>{escape(citation.quote if citation else '')}</p>
            </article>
            """
        )
    return "".join(cards)


def _ideas_for_filter(bundle: ThreadBundle, active_filter: str):
    if active_filter == "winner" and bundle.tournament:
        return [idea for idea in bundle.ideas if idea.idea_id == bundle.tournament.winner_idea_id]
    if active_filter in {"pending", "shortlisted", "rejected"}:
        return [idea for idea in bundle.ideas if idea.review_status == active_filter]
    return list(bundle.ideas)


def _render_idea_cards(bundle: ThreadBundle, active_filter: str = "all") -> str:
    rankings = {item.idea_id: item for item in bundle.tournament.rankings} if bundle.tournament else {}
    cards = []
    for idea in _ideas_for_filter(bundle, active_filter):
        score = _idea_display_score(bundle, idea)
        winner_flag = "true" if bundle.tournament and idea.idea_id == bundle.tournament.winner_idea_id else "false"
        cards.append(
            f"""
            <article class="idea-card" data-idea-card data-status="{escape(idea.review_status)}" data-winner="{winner_flag}">
              <div class="idea-topline">
                <span class="status-pill status-{escape(idea.review_status)}">{escape(idea.review_status)}</span>
                <span class="score-pill">{score:.1f}</span>
              </div>
              <h3>{escape(idea.title)}</h3>
              <p class="idea-hypothesis">{escape(idea.hypothesis)}</p>
              <div class="idea-evidence-strip">{_render_support_tags(idea.supporting_evidence_ids)}</div>
              <p class="idea-revision">{escape(idea.critique.revision_note if idea.critique else '')}</p>
              <textarea data-note-for="{escape(idea.idea_id)}" placeholder="Screening note">{escape(idea.review_note)}</textarea>
              <div class="idea-actions">
                <button class="ghost" type="button" onclick="reviewIdea('{escape(bundle.thread.thread_id)}', '{escape(idea.idea_id)}', 'shortlisted')">Shortlist</button>
                <button class="ghost danger" type="button" onclick="reviewIdea('{escape(bundle.thread.thread_id)}', '{escape(idea.idea_id)}', 'rejected')">Reject</button>
                <button class="ghost muted" type="button" onclick="reviewIdea('{escape(bundle.thread.thread_id)}', '{escape(idea.idea_id)}', 'pending')">Reset</button>
              </div>
            </article>
            """
        )
    return "".join(cards) if cards else '<div class="empty">No ideas in this filter yet.</div>'


def _render_support_tags(supporting_ids: list[str]) -> str:
    if not supporting_ids:
        return '<span class="support-tag muted">No support linked</span>'
    return "".join(f'<span class="support-tag">{escape(item)}</span>' for item in supporting_ids[:4])
