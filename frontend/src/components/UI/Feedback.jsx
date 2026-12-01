import { ArrowPathIcon, ExclamationCircleIcon } from "@heroicons/react/24/outline";

export function ErrorMessage({ message }) {
  if (!message) return null;
  return <p className="error-message" role="alert"><ExclamationCircleIcon aria-hidden="true" />{message}</p>;
}

export function Loading({ label = "Loading…" }) {
  return <p className="loading" role="status"><ArrowPathIcon aria-hidden="true" />{label}</p>;
}

export function EmptyState({ icon: Icon, title, description, children }) {
  return (
    <div className="empty-state">
      {Icon && <div className="empty-icon"><Icon aria-hidden="true" /></div>}
      <h3>{title}</h3>
      {description && <p>{description}</p>}
      {children}
    </div>
  );
}
