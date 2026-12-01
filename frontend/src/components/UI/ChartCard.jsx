export default function ChartCard({ title, children }) {
  return (
    <section className="surface">
      <h2>{title}</h2>
      {children}
    </section>
  );
}
