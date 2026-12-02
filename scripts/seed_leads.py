import random
from decimal import Decimal

from faker import Faker
from sqlalchemy.orm import Session

from app.crud import create_lead, create_source
from app.database import Base, engine, get_db
from app.models import Source
from app.schemas import LeadCreate

STAGES = ["New", "Contacted", "Qualified", "Proposal", "Won", "Lost"]
CURRENCIES = ["USD", "INR", "EUR", "GBP"]
SOURCES = ["Referral", "Website", "LinkedIn", "Outbound", "Event"]


def seed_database(db: Session, count: int = 500, seed: int = 42) -> int:
    Base.metadata.create_all(bind=engine)
    fake = Faker()
    Faker.seed(seed)
    random.seed(seed)

    source_objs: list[Source] = []
    for src_name in SOURCES:
        existing = db.query(Source).filter(Source.name == src_name).first()
        if existing is None:
            existing = create_source(db, name=src_name, description=f"{src_name} acquisition channel")
        source_objs.append(existing)

    created = 0
    for _ in range(count):
        src = random.choice(source_objs)
        payload = LeadCreate(
            source_id=src.id,
            name=fake.name(),
            company=fake.company(),
            email=fake.company_email(),
            phone=fake.phone_number()[:25],
            stage=random.choice(STAGES),  # type: ignore[arg-type]
            value=Decimal(str(random.randint(500, 50000))),
            currency=random.choice(CURRENCIES),  # type: ignore[arg-type]
            notes=fake.sentence(nb_words=8),
        )
        create_lead(db, payload)
        created += 1

    return created


if __name__ == "__main__":
    db_gen = get_db()
    session = next(db_gen)
    try:
        total = seed_database(session, count=500)
        print(f"Seeded {total} leads successfully.")
    finally:
        try:
            next(db_gen)
        except StopIteration:
            pass