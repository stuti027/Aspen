import {
  Check,
  CircleAlert,
  FileText,
  FlaskConical,
  LayoutGrid,
} from "lucide-react";
import logoAsset from "../assets/logo.png";

export default function LandingPreview() {
  return (
    <div className="landing-preview" role="img" aria-label="Aspen dashboard preview showing all systems tested">
      <aside className="landing-preview-sidebar">
        <img className="landing-preview-logo" src={logoAsset} alt="" />
        <span className="landing-preview-nav active"><LayoutGrid size={15} />Overview</span>
        <span className="landing-preview-nav"><FlaskConical size={15} />Tests</span>
        <span className="landing-preview-nav"><CircleAlert size={15} />Issues</span>
        <span className="landing-preview-nav"><FileText size={15} />Reports</span>
      </aside>
      <div className="landing-preview-content">
        <span className="landing-preview-check"><Check size={20} strokeWidth={3} /></span>
        <strong>All systems tested!</strong>
        <span className="landing-preview-skeleton skeleton-wide" />
        <span className="landing-preview-skeleton skeleton-medium" />
        <span className="landing-preview-skeleton skeleton-short" />
      </div>
    </div>
  );
}
