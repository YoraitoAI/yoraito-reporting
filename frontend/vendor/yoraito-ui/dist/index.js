import { jsxs as a, jsx as e, Fragment as C } from "react/jsx-runtime";
import { useState as b, useMemo as k, useRef as w } from "react";
function F({
  messages: r,
  onSend: n,
  busy: c = !1,
  disabled: y = !1,
  title: i = "Assistant",
  placeholder: d = "Ask a question"
}) {
  const [l, m] = b(""), h = (s) => {
    s.preventDefault();
    const o = l.trim();
    !o || c || y || (n(o), m(""));
  };
  return /* @__PURE__ */ a("section", { className: "yr-chat", "aria-label": i, children: [
    /* @__PURE__ */ a("header", { className: "yr-chat-head", children: [
      /* @__PURE__ */ e("h2", { children: i }),
      c ? /* @__PURE__ */ e("span", { className: "yr-badge yr-badge-busy", children: "Working" }) : null
    ] }),
    /* @__PURE__ */ e("ol", { className: "yr-chat-list", "aria-live": "polite", children: r.map((s, o) => {
      var t;
      return /* @__PURE__ */ a("li", { className: `yr-msg yr-msg-${s.role}`, children: [
        /* @__PURE__ */ e("span", { className: "yr-msg-role", children: s.role }),
        /* @__PURE__ */ e("p", { className: "yr-msg-text", children: s.content }),
        (t = s.toolCalls) != null && t.length ? /* @__PURE__ */ e("ul", { className: "yr-tools", "aria-label": "Tool calls", children: s.toolCalls.map((u, v) => /* @__PURE__ */ a("li", { className: `yr-tool yr-tool-${u.status ?? "ok"}`, children: [
          /* @__PURE__ */ e("span", { className: "yr-tool-name", children: u.name }),
          /* @__PURE__ */ e("span", { className: "yr-tool-status", children: u.status ?? "ok" })
        ] }, u.id ?? `${u.name}-${v}`)) }) : null
      ] }, s.id ?? o);
    }) }),
    /* @__PURE__ */ a("form", { className: "yr-chat-form", onSubmit: h, children: [
      /* @__PURE__ */ e("label", { className: "yr-sr", htmlFor: "yr-chat-input", children: d }),
      /* @__PURE__ */ e(
        "textarea",
        {
          id: "yr-chat-input",
          className: "yr-input",
          rows: 2,
          value: l,
          placeholder: d,
          disabled: y || c,
          onChange: (s) => m(s.target.value),
          onKeyDown: (s) => {
            s.key === "Enter" && !s.shiftKey && h(s);
          }
        }
      ),
      /* @__PURE__ */ e("button", { className: "yr-button", type: "submit", disabled: y || c || !l.trim(), children: c ? "Sending" : "Send" })
    ] })
  ] });
}
function D(r) {
  return r < 1024 ? `${r} B` : r < 1024 * 1024 ? `${(r / 1024).toFixed(1)} KB` : `${(r / (1024 * 1024)).toFixed(1)} MB`;
}
function P({ manifest: r, verification: n, title: c = "Evidence pack" }) {
  var i, d;
  const y = n == null ? void 0 : n.ok;
  return /* @__PURE__ */ a("section", { className: "yr-evidence", "aria-label": c, children: [
    /* @__PURE__ */ a("header", { className: "yr-evidence-head", children: [
      /* @__PURE__ */ e("h2", { children: c }),
      y === void 0 ? /* @__PURE__ */ e("span", { className: "yr-badge", children: "Not checked" }) : y ? /* @__PURE__ */ e("span", { className: "yr-badge yr-badge-ok", role: "status", children: "Verified" }) : /* @__PURE__ */ e("span", { className: "yr-badge yr-badge-bad", role: "alert", children: "Not verified" })
    ] }),
    /* @__PURE__ */ a("dl", { className: "yr-dl", children: [
      /* @__PURE__ */ a("div", { children: [
        /* @__PURE__ */ e("dt", { children: "Tool" }),
        /* @__PURE__ */ a("dd", { children: [
          r.tool,
          r.version ? ` ${r.version}` : ""
        ] })
      ] }),
      r.createdAt ? /* @__PURE__ */ a("div", { children: [
        /* @__PURE__ */ e("dt", { children: "Created" }),
        /* @__PURE__ */ e("dd", { children: r.createdAt })
      ] }) : null,
      /* @__PURE__ */ a("div", { children: [
        /* @__PURE__ */ e("dt", { children: "Files" }),
        /* @__PURE__ */ e("dd", { children: r.files.length })
      ] }),
      /* @__PURE__ */ a("div", { children: [
        /* @__PURE__ */ e("dt", { children: "Chain entries" }),
        /* @__PURE__ */ e("dd", { children: r.chain ?? 0 })
      ] }),
      /* @__PURE__ */ a("div", { children: [
        /* @__PURE__ */ e("dt", { children: "Signed" }),
        /* @__PURE__ */ e("dd", { children: r.signed ? "Yes" : "No" })
      ] })
    ] }),
    (i = n == null ? void 0 : n.errors) != null && i.length ? /* @__PURE__ */ e("ul", { className: "yr-errors", "aria-label": "Verification errors", children: n.errors.map((l) => /* @__PURE__ */ e("li", { children: l }, l)) }) : null,
    /* @__PURE__ */ e("h3", { children: "Files" }),
    /* @__PURE__ */ e("ul", { className: "yr-files", children: r.files.map((l) => /* @__PURE__ */ a("li", { children: [
      /* @__PURE__ */ e("span", { className: "yr-file-name", children: l.name }),
      /* @__PURE__ */ e("span", { className: "yr-file-meta", children: D(l.bytes) }),
      /* @__PURE__ */ e("code", { className: "yr-hash", title: l.sha256, children: l.sha256.slice(0, 12) })
    ] }, l.name)) }),
    (d = r.links) != null && d.length ? /* @__PURE__ */ a(C, { children: [
      /* @__PURE__ */ e("h3", { children: "Links" }),
      /* @__PURE__ */ e("ul", { className: "yr-links", children: r.links.map((l, m) => /* @__PURE__ */ a("li", { children: [
        /* @__PURE__ */ e("span", { children: l.from }),
        " ",
        /* @__PURE__ */ e("span", { className: "yr-relation", children: l.relation }),
        " ",
        /* @__PURE__ */ e("span", { children: l.to })
      ] }, `${l.from}-${l.to}-${m}`)) })
    ] }) : null
  ] });
}
function B({ items: r, onDecision: n, onSignOff: c, signed: y = !1, title: i = "Review" }) {
  const [d, l] = b(""), m = r.filter((h) => (h.status ?? "pending") === "pending").length;
  return /* @__PURE__ */ a("section", { className: "yr-review", "aria-label": i, children: [
    /* @__PURE__ */ a("header", { className: "yr-review-head", children: [
      /* @__PURE__ */ e("h2", { children: i }),
      /* @__PURE__ */ a("span", { className: "yr-badge", children: [
        m,
        " pending"
      ] })
    ] }),
    /* @__PURE__ */ e("ul", { className: "yr-review-list", children: r.map((h) => {
      const s = h.status ?? "pending";
      return /* @__PURE__ */ a("li", { className: `yr-review-item yr-review-${s}`, children: [
        /* @__PURE__ */ a("div", { children: [
          /* @__PURE__ */ e("h3", { children: h.title }),
          h.detail ? /* @__PURE__ */ e("p", { children: h.detail }) : null
        ] }),
        /* @__PURE__ */ e("span", { className: `yr-status yr-status-${s}`, children: s }),
        /* @__PURE__ */ e("div", { className: "yr-review-actions", role: "group", "aria-label": `Decision for ${h.title}`, children: ["approved", "queried", "rejected"].map((o) => /* @__PURE__ */ e(
          "button",
          {
            type: "button",
            className: "yr-button yr-button-small",
            disabled: y || s === o,
            onClick: () => n(h.id, o, d),
            children: o === "approved" ? "Approve" : o === "queried" ? "Query" : "Reject"
          },
          o
        )) })
      ] }, h.id);
    }) }),
    /* @__PURE__ */ e("label", { className: "yr-label", htmlFor: "yr-review-comment", children: "Comment" }),
    /* @__PURE__ */ e(
      "textarea",
      {
        id: "yr-review-comment",
        className: "yr-input",
        rows: 2,
        value: d,
        onChange: (h) => l(h.target.value)
      }
    ),
    /* @__PURE__ */ a("div", { className: "yr-review-foot", children: [
      /* @__PURE__ */ e("span", { children: y ? "Signed off" : m ? `${m} item${m === 1 ? "" : "s"} still pending` : "Ready to sign off" }),
      /* @__PURE__ */ e("button", { className: "yr-button", type: "button", onClick: c, disabled: y || m > 0 || !c, children: y ? "Signed off" : "Sign off" })
    ] })
  ] });
}
function j({
  rows: r,
  columns: n,
  pageSize: c = 25,
  onRowClick: y,
  empty: i = "No rows"
}) {
  const [d, l] = b(null), [m, h] = b(0), s = k(() => d ? [...r].sort((p, f) => {
    const g = p[d.key], x = f[d.key];
    return typeof g == "number" && typeof x == "number" ? (g - x) * d.dir : String(g ?? "").localeCompare(String(x ?? "")) * d.dir;
  }) : r, [r, d]), o = Math.max(1, Math.ceil(s.length / c)), t = Math.min(m, o - 1), u = s.slice(t * c, t * c + c), v = (p) => {
    l((f) => (f == null ? void 0 : f.key) === p ? { key: p, dir: f.dir === 1 ? -1 : 1 } : { key: p, dir: 1 }), h(0);
  };
  return /* @__PURE__ */ a("div", { className: "yr-grid", children: [
    /* @__PURE__ */ a("table", { children: [
      /* @__PURE__ */ e("thead", { children: /* @__PURE__ */ e("tr", { children: n.map((p) => /* @__PURE__ */ e("th", { scope: "col", "aria-sort": (d == null ? void 0 : d.key) === p.key ? d.dir === 1 ? "ascending" : "descending" : "none", children: /* @__PURE__ */ a("button", { type: "button", className: "yr-grid-sort", onClick: () => v(p.key), children: [
        p.header,
        (d == null ? void 0 : d.key) === p.key ? d.dir === 1 ? " ↑" : " ↓" : ""
      ] }) }, p.key)) }) }),
      /* @__PURE__ */ e("tbody", { children: u.length === 0 ? /* @__PURE__ */ e("tr", { children: /* @__PURE__ */ e("td", { colSpan: n.length, className: "yr-grid-empty", children: i }) }) : u.map((p, f) => /* @__PURE__ */ e("tr", { onClick: y ? () => y(p) : void 0, className: y ? "yr-grid-row-click" : void 0, children: n.map((g) => /* @__PURE__ */ e("td", { className: g.numeric ? "yr-num" : void 0, children: String(p[g.key] ?? "") }, g.key)) }, f)) })
    ] }),
    o > 1 ? /* @__PURE__ */ a("div", { className: "yr-grid-foot", children: [
      /* @__PURE__ */ a("span", { children: [
        "Page ",
        t + 1,
        " of ",
        o
      ] }),
      /* @__PURE__ */ a("div", { className: "yr-grid-buttons", children: [
        /* @__PURE__ */ e("button", { type: "button", className: "yr-button yr-button-small", disabled: t === 0, onClick: () => h(t - 1), children: "Previous" }),
        /* @__PURE__ */ e("button", { type: "button", className: "yr-button yr-button-small", disabled: t >= o - 1, onClick: () => h(t + 1), children: "Next" })
      ] })
    ] }) : null
  ] });
}
const S = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], A = (r, n, c) => `${r.toString().padStart(4, "0")}-${n.toString().padStart(2, "0")}-${c.toString().padStart(2, "0")}`;
function E({ month: r, selected: n, events: c = {}, onSelect: y, weekend: i = [5, 6] }) {
  const d = k(() => {
    const [l, m] = r.split("-").map(Number), s = (new Date(Date.UTC(l, m - 1, 1)).getUTCDay() + 6) % 7, o = new Date(Date.UTC(l, m, 0)).getUTCDate(), t = Array(s).fill(null);
    for (let u = 1; u <= o; u += 1) t.push(A(l, m, u));
    for (; t.length % 7; ) t.push(null);
    return t;
  }, [r]);
  return /* @__PURE__ */ e("section", { className: "yr-calendar", "aria-label": `Calendar for ${r}`, children: /* @__PURE__ */ a("div", { className: "yr-calendar-grid", role: "grid", children: [
    S.map((l) => /* @__PURE__ */ e("div", { className: "yr-calendar-head", role: "columnheader", children: l }, l)),
    d.map((l, m) => {
      if (!l) return /* @__PURE__ */ e("span", { className: "yr-calendar-cell yr-calendar-empty" }, `empty-${m}`);
      const h = ((/* @__PURE__ */ new Date(`${l}T00:00:00Z`)).getUTCDay() + 6) % 7, s = ["yr-calendar-cell"];
      return i.includes(h) && s.push("yr-calendar-weekend"), l === n && s.push("yr-calendar-selected"), c[l] && s.push("yr-calendar-event"), /* @__PURE__ */ a(
        "button",
        {
          type: "button",
          role: "gridcell",
          className: s.join(" "),
          "aria-label": c[l] ? `${l}: ${c[l]}` : l,
          "aria-selected": l === n,
          onClick: () => y == null ? void 0 : y(l),
          children: [
            /* @__PURE__ */ e("span", { children: Number(l.slice(8)) }),
            c[l] ? /* @__PURE__ */ e("small", { children: c[l] }) : null
          ]
        },
        l
      );
    })
  ] }) });
}
const N = 28;
function $(r) {
  const n = r.map((c) => c.value);
  return { min: Math.min(0, ...n), max: Math.max(1, ...n) };
}
function U({ data: r, height: n = 180, title: c = "Bar chart", format: y = (i) => String(i) }) {
  const i = Math.max(240, r.length * 64), { min: d, max: l } = $(r), m = (s) => n - N - (s - d) / (l - d || 1) * (n - N * 2), h = r.length ? (i - N * 2) / r.length : 0;
  return /* @__PURE__ */ a("figure", { className: "yr-chart", children: [
    /* @__PURE__ */ a("svg", { role: "img", "aria-label": c, viewBox: `0 0 ${i} ${n}`, width: "100%", height: n, children: [
      /* @__PURE__ */ e("title", { children: c }),
      r.map((s, o) => {
        const t = N + o * h + 6, u = m(s.value);
        return /* @__PURE__ */ a("g", { children: [
          /* @__PURE__ */ e("rect", { x: t, y: u, width: Math.max(4, h - 12), height: n - N - u, fill: "var(--yr-gold)" }),
          /* @__PURE__ */ e("text", { x: t + (h - 12) / 2, y: n - 8, textAnchor: "middle", fontSize: "10", fill: "var(--yr-body)", children: s.label }),
          /* @__PURE__ */ e("text", { x: t + (h - 12) / 2, y: Math.max(12, u - 4), textAnchor: "middle", fontSize: "10", fill: "var(--yr-ink)", children: y(s.value) })
        ] }, s.label);
      })
    ] }),
    /* @__PURE__ */ e("figcaption", { className: "yr-sr", children: c })
  ] });
}
function K({ data: r, height: n = 180, title: c = "Line chart", format: y = (i) => String(i) }) {
  const i = Math.max(300, r.length * 56), { min: d, max: l } = $(r), m = (o) => N + o / Math.max(1, r.length - 1) * (i - N * 2), h = (o) => n - N - (o - d) / (l - d || 1) * (n - N * 2), s = r.map((o, t) => `${m(t)},${h(o.value)}`).join(" ");
  return /* @__PURE__ */ a("figure", { className: "yr-chart", children: [
    /* @__PURE__ */ a("svg", { role: "img", "aria-label": c, viewBox: `0 0 ${i} ${n}`, width: "100%", height: n, children: [
      /* @__PURE__ */ e("title", { children: c }),
      /* @__PURE__ */ e("polyline", { points: s, fill: "none", stroke: "var(--yr-ink)", strokeWidth: "2" }),
      r.map((o, t) => /* @__PURE__ */ a("g", { children: [
        /* @__PURE__ */ e("circle", { cx: m(t), cy: h(o.value), r: "3", fill: "var(--yr-gold)" }),
        /* @__PURE__ */ e("text", { x: m(t), y: n - 8, textAnchor: "middle", fontSize: "10", fill: "var(--yr-body)", children: o.label }),
        /* @__PURE__ */ e("text", { x: m(t), y: Math.max(12, h(o.value) - 8), textAnchor: "middle", fontSize: "10", fill: "var(--yr-ink)", children: y(o.value) })
      ] }, o.label))
    ] }),
    /* @__PURE__ */ e("figcaption", { className: "yr-sr", children: c })
  ] });
}
function L({ onFiles: r, accept: n, multiple: c = !0, label: y = "Drop files here or choose", disabled: i = !1 }) {
  const d = w(null), [l, m] = b(!1), [h, s] = b([]), o = (t) => {
    if (!t || i) return;
    const u = Array.from(t);
    u.length && (s(u.map((v) => v.name)), r(u));
  };
  return /* @__PURE__ */ a(
    "section",
    {
      className: `yr-drop${l ? " yr-drop-over" : ""}${i ? " yr-drop-disabled" : ""}`,
      "aria-label": "File upload",
      onDragOver: (t) => {
        t.preventDefault(), i || m(!0);
      },
      onDragLeave: () => m(!1),
      onDrop: (t) => {
        t.preventDefault(), m(!1), o(t.dataTransfer.files);
      },
      children: [
        /* @__PURE__ */ e(
          "input",
          {
            ref: d,
            className: "yr-sr",
            type: "file",
            accept: n,
            multiple: c,
            disabled: i,
            onChange: (t) => o(t.target.files)
          }
        ),
        /* @__PURE__ */ e("button", { type: "button", className: "yr-button", disabled: i, onClick: () => {
          var t;
          return (t = d.current) == null ? void 0 : t.click();
        }, children: y }),
        /* @__PURE__ */ e("p", { className: "yr-drop-hint", children: n ? `Accepted: ${n}` : "Any file" }),
        h.length ? /* @__PURE__ */ e("ul", { className: "yr-drop-list", children: h.map((t) => /* @__PURE__ */ e("li", { children: t }, t)) }) : null
      ]
    }
  );
}
function W({ title: r, nav: n, actions: c, children: y }) {
  return /* @__PURE__ */ a("div", { className: "yr-shell", children: [
    /* @__PURE__ */ a("aside", { className: "yr-shell-side", children: [
      /* @__PURE__ */ e("a", { className: "yr-shell-brand", href: "/", children: r }),
      /* @__PURE__ */ e("nav", { "aria-label": "Primary", children: n.map((i) => /* @__PURE__ */ e("a", { href: i.href, className: i.active ? "yr-shell-nav-active" : void 0, "aria-current": i.active ? "page" : void 0, children: i.label }, i.href)) })
    ] }),
    /* @__PURE__ */ a("div", { className: "yr-shell-main", children: [
      /* @__PURE__ */ a("header", { className: "yr-shell-head", children: [
        /* @__PURE__ */ e("span", { className: "yr-shell-title", children: r }),
        c ? /* @__PURE__ */ e("div", { className: "yr-shell-actions", children: c }) : null
      ] }),
      /* @__PURE__ */ e("main", { className: "yr-shell-content", children: y })
    ] })
  ] });
}
export {
  W as AppShell,
  U as BarChart,
  E as Calendar,
  F as ChatPanel,
  j as DataGrid,
  P as EvidencePanel,
  L as FileDrop,
  K as LineChart,
  B as ReviewPanel
};
