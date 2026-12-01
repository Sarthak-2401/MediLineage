const labels = {
  finding: "A DNA change to discuss",
  uncertain: "More information needed",
  benign: "Reviewed changes look harmless",
};

export function geneticReviewLabel(status) {
  return labels[status] || "Awaiting review";
}
