from database.db import db


class Variant(db.Model):
    __tablename__ = "variants"

    id = db.Column(db.Integer, primary_key=True)
    gene = db.Column(db.String(120), nullable=False)
    mutation = db.Column(db.String(120), nullable=False)
    risk_level = db.Column(db.String(50), default="Unknown")
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"))
    reference = db.relationship("VariantReference", uselist=False, cascade="all, delete-orphan")

    def to_dict(self):
        reference = self.reference
        return {
            "id": self.id, "gene": self.gene, "mutation": self.mutation,
            "variation_id": reference.variation_id if reference else None,
            "zygosity": reference.zygosity if reference else None,
            "evidence": reference.evidence if reference else None,
        }


class VariantReference(db.Model):
    __table_args__ = (db.UniqueConstraint("patient_id", "variation_id"),)

    variant_id = db.Column(db.Integer, db.ForeignKey("variants.id"), primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False)
    variation_id = db.Column(db.Integer, nullable=False)
    zygosity = db.Column(db.String(24), nullable=False)
    evidence = db.Column(db.JSON, nullable=False)
