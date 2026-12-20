from sqlalchemy import Float, ForeignKey, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    pass


class Portfolio(Base):
    __tablename__ = "portfolios"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    description: Mapped[str] = mapped_column(String(255))
    returns: Mapped[list["DailyReturn"]] = relationship(
        back_populates="portfolio", order_by="DailyReturn.date"
    )


class DailyReturn(Base):
    __tablename__ = "daily_returns"

    id: Mapped[int] = mapped_column(primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"), index=True)
    date: Mapped[str] = mapped_column(String(10))
    value: Mapped[float] = mapped_column(Float)
    portfolio: Mapped[Portfolio] = relationship(back_populates="returns")


def make_engine(url: str):
    if url.startswith("sqlite") and ":memory:" in url:
        return create_engine(
            url, connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
    return create_engine(url, pool_pre_ping=True)


def init_db(engine) -> None:
    Base.metadata.create_all(engine)


def get_portfolio(session: Session, name: str):
    return session.scalars(select(Portfolio).where(Portfolio.name == name)).first()
