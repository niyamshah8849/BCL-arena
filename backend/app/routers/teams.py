from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select, delete, or_
from sqlalchemy.exc import IntegrityError
from ..database import get_db
from ..models import (
    Team, Admin, Match, Innings, Delivery, BattingScore, BowlingScore,
    Player, TournamentTeam,
)
from ..schemas import TeamCreate, TeamOut
from ..auth import get_current_admin
from ..scoring_engine import rebuild_tournament_points

router = APIRouter(prefix="/api/admin/teams", tags=["teams"])


@router.get("", response_model=list[TeamOut])
def list_teams(db: Session = Depends(get_db), _: Admin = Depends(get_current_admin)):
    return db.execute(select(Team).order_by(Team.name)).scalars().all()


@router.post("", response_model=TeamOut)
def create_team(payload: TeamCreate, db: Session = Depends(get_db), _: Admin = Depends(get_current_admin)):
    exists = db.execute(select(Team).where(Team.name == payload.name)).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=400, detail="Team name already exists")
    team = Team(**payload.model_dump())
    db.add(team)
    db.commit()
    db.refresh(team)
    return team


@router.put("/{team_id}", response_model=TeamOut)
def update_team(team_id: int, payload: TeamCreate, db: Session = Depends(get_db), _: Admin = Depends(get_current_admin)):
    team = db.get(Team, team_id)
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    for k, v in payload.model_dump().items():
        setattr(team, k, v)
    db.commit()
    db.refresh(team)
    return team


@router.delete("/{team_id}")
def delete_team(team_id: int, db: Session = Depends(get_db), _: Admin = Depends(get_current_admin)):
    team = db.get(Team, team_id)
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")

    # Removing a team also removes everything that depends on it: its players,
    # tournament entries and any match it took part in (with all innings,
    # deliveries and scorecards). This avoids foreign-key failures.
    try:
        matches = db.execute(
            select(Match).where(or_(
                Match.team_a_id == team_id,
                Match.team_b_id == team_id,
                Match.toss_winner_team_id == team_id,
                Match.batting_first_team_id == team_id,
                Match.winner_team_id == team_id,
            ))
        ).scalars().all()
        match_ids = [m.id for m in matches]
        tournament_ids = {m.tournament_id for m in matches if m.tournament_id}

        player_ids = db.execute(select(Player.id).where(Player.team_id == team_id)).scalars().all()

        if match_ids:
            innings_ids = db.execute(
                select(Innings.id).where(Innings.match_id.in_(match_ids))
            ).scalars().all()
            if innings_ids:
                db.execute(delete(Delivery).where(Delivery.innings_id.in_(innings_ids)))
                db.execute(delete(BattingScore).where(BattingScore.innings_id.in_(innings_ids)))
                db.execute(delete(BowlingScore).where(BowlingScore.innings_id.in_(innings_ids)))
                db.execute(delete(Innings).where(Innings.id.in_(innings_ids)))
            db.execute(delete(Match).where(Match.id.in_(match_ids)))

        db.execute(delete(TournamentTeam).where(TournamentTeam.team_id == team_id))
        if player_ids:
            db.execute(delete(Player).where(Player.id.in_(player_ids)))
        db.delete(team)

        # Keep tournament standings accurate after removing any matches.
        for t_id in tournament_ids:
            rebuild_tournament_points(db, t_id)

        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Team could not be deleted because other records still reference it.",
        )

    return {
        "ok": True,
        "deleted_matches": len(match_ids),
        "deleted_players": len(player_ids),
    }
