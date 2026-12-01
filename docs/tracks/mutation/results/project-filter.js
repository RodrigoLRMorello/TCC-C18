"use strict";

const filter = document.querySelector(".project-filter");
const select = filter.querySelector("select");
const count = filter.querySelector("[role='status']");
const languageLinks = new Map(Array.from(
  document.querySelectorAll(".detail-nav a"),
  (link) => [link.getAttribute("href"), link],
));
const tables = Array.from(document.querySelectorAll(".detail-table"), (region) => ({
  region,
  calculation: region.closest(".calculation"),
  heading: region.previousElementSibling,
  rows: Array.from(region.querySelectorAll("tbody tr"), (row) => ({
    element: row,
    project: row.querySelector("th[scope='row']").textContent.trim(),
  })),
}));
const projects = new Set(tables.flatMap(({ rows }) => rows.map(({ project }) => project)));

for (const project of [...projects].sort()) {
  select.add(new Option(project, project));
}

function applyFilter() {
  let visibleRows = 0;
  for (const { region, calculation, heading, rows } of tables) {
    let visibleInTable = 0;
    for (const { element, project } of rows) {
      const matches = select.value === "" || project === select.value;
      element.hidden = !matches;
      visibleInTable += Number(matches);
    }
    region.hidden = visibleInTable === 0;
    if (calculation) {
      calculation.hidden = region.hidden;
      continue;
    }
    if (heading?.matches("h2")) {
      heading.hidden = region.hidden;
      const link = languageLinks.get(`#${heading.id}`);
      if (link) {
        link.hidden = region.hidden;
      }
    }
    visibleRows += visibleInTable;
  }
  const label = visibleRows === 1 ? "comparação" : "comparações";
  count.textContent = select.value ?
    `${visibleRows} ${label} para ${select.value}.` :
    `${visibleRows} ${label} em ${projects.size} projetos.`;
}

select.addEventListener("change", applyFilter);
filter.hidden = false;
applyFilter();
