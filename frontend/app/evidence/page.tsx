import { EvidenceExplorer } from "../components/EvidenceExplorer";
import { Notice } from "../components/Notice";

export default function EvidencePage() {
  return (
    <section>
      <h1 className="text-2xl font-bold">Evidence</h1>
      <EvidenceExplorer />
      <Notice />
    </section>
  );
}
