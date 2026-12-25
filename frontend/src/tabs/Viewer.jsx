import ResumeViewer from "../ResumeViewer.jsx";

export default function Viewer({ r, file, onOpenStudio }) {
  const name = (r.parsed.contact.name || "Resume").trim().replace(/\s+/g, "_") + "_Resume";
  return (
    <>
      <h2>Your resume</h2>
      <p className="muted">View the resume as a page, as LaTeX code or as plain text. To see it with the suggested changes applied, use “Update resume”.</p>
      <ResumeViewer view={r.view} file={file} name={name} onOpenStudio={() => onOpenStudio(r.view.source_latex || r.view.latex)} />
    </>
  );
}
