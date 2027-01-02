"""
Keiba API - 馬情報Repository

馬情報、次走情報、騎手情報に関する
データベース取得処理を提供します。

RouterからDBアクセス処理を分離し、
データ取得処理を一元管理します。
"""

from sqlalchemy import or_
from sqlalchemy.orm import Session

from models.horse import Horse
from models.jockey import Jockey
from models.next_race import NextRace
from schemas import HorseSaveRequest, NextRaceSaveRequest


def get_horses_with_next_race(
    db: Session,
    keyword: str | None = None,
) -> list[tuple[Horse, NextRace | None]]:
    """
    馬一覧および次走情報取得

    馬情報と次走情報を外部結合して取得する。
    検索キーワードが指定された場合は、
    馬名または次走レース名による部分一致検索を行う。

    Args:
        db: データベースセッション
        keyword: 検索キーワード

    Returns:
        馬情報と次走情報の組み合わせ一覧。
        次走情報がない場合、NextRaceはNone。
    """

    # 馬情報と次走情報を外部結合
    query = db.query(Horse, NextRace).outerjoin(
        NextRace,
        Horse.id == NextRace.horse_id,
    )

    # 検索キーワードが指定された場合
    if keyword:
        query = query.filter(
            or_(
                Horse.name.contains(keyword),
                (
                    NextRace.race_name.is_not(None)
                    & NextRace.race_name.contains(keyword)
                ),
            )
        )

    # 馬名順で取得
    return query.order_by(Horse.name).all()


def get_horse_by_id(
    db: Session,
    horse_id: int,
) -> Horse | None:
    """
    馬IDによる馬情報取得

    指定された馬IDに一致する馬情報を取得する。

    Args:
        db: データベースセッション
        horse_id: 取得対象の馬ID

    Returns:
        対象の馬情報。存在しない場合はNone。
    """

    return db.query(Horse).filter(Horse.id == horse_id).first()


def get_next_race_by_horse_id(
    db: Session,
    horse_id: int,
) -> NextRace | None:
    """
    馬IDによる次走情報取得

    指定された馬IDに一致する次走情報を取得する。

    Args:
        db: データベースセッション
        horse_id: 取得対象の馬ID

    Returns:
        対象馬の次走情報。存在しない場合はNone。
    """

    return db.query(NextRace).filter(NextRace.horse_id == horse_id).first()


def get_jockey_by_id(
    db: Session,
    jockey_id: int,
) -> Jockey | None:
    """
    騎手IDによる騎手情報取得

    指定された騎手IDに一致する騎手情報を取得する。

    Args:
        db: データベースセッション
        jockey_id: 取得対象の騎手ID

    Returns:
        対象の騎手情報。存在しない場合はNone。
    """

    return db.query(Jockey).filter(Jockey.id == jockey_id).first()


def create_horse(
    db: Session,
    request: HorseSaveRequest,
) -> Horse:
    """
    馬情報登録

    リクエストで受け取った馬情報を
    horseテーブルへ登録する。

    Args:
        db: データベースセッション
        request: 馬情報登録リクエスト

    Returns:
        登録対象の馬情報。
    """

    # リクエストから馬情報を生成
    horse = Horse(
        # 馬名
        name=request.horse_name,
        # 性別区分
        sex_type=request.sex_type,
        # 生年月日
        birth_date=request.birth_date,
        # 血統（父）
        sire=request.sire,
        # 血統（母）
        dam=request.dam,
        # 血統（母父）
        bms=request.bms,
        # 脚質区分
        running_style_type=request.running_style_type,
        # 現役・引退区分
        status_type=request.status_type,
        # メモ
        memo=request.memo,
    )

    # 馬情報をDBセッションへ追加
    db.add(horse)

    # SQLを実行し、登録した馬IDを取得
    # この時点ではトランザクションを確定しない。
    db.flush()

    # 登録対象の馬情報を返却
    return horse


def create_next_race(
    db: Session,
    horse_id: int,
    request: NextRaceSaveRequest,
) -> NextRace:
    """
    次走情報登録

    リクエストで受け取った次走情報を
    next_raceテーブルへ登録する。

    Args:
        db: データベースセッション
        horse_id: 登録した馬ID
        request: 次走情報登録リクエスト

    Returns:
        登録対象の次走情報。
    """

    # リクエストから次走情報を生成
    next_race = NextRace(
        # 馬ID
        horse_id=horse_id,
        # レース名
        race_name=request.race_name,
        # 枠順
        bracket_number=request.bracket_number,
        # 馬番
        horse_number=request.horse_number,
        # 斤量
        weight_carried=request.weight_carried,
        # 騎手ID
        jockey_id=request.jockey_id,
    )

    # 次走情報をDBセッションへ追加
    db.add(next_race)

    # SQLを実行し、登録した次走情報IDを取得
    # この時点ではトランザクションを確定しない。
    db.flush()

    # 登録対象の次走情報を返却
    return next_race


def update_horse(
    db: Session,
    horse: Horse,
    request: HorseSaveRequest,
) -> None:
    """
    馬情報更新

    リクエストで受け取った馬情報を
    horseテーブルへ更新する。

    Args:
        db: データベースセッション
        horse: 更新対象の馬情報
        request: 馬情報更新リクエスト
    """

    # リクエストから馬情報を更新
    # 馬名
    horse.name = request.horse_name
    # 性別区分
    horse.sex_type = request.sex_type
    # 生年月日
    horse.birth_date = request.birth_date
    # 血統（父）
    horse.sire = request.sire
    # 血統（母）
    horse.dam = request.dam
    # 血統（母父）
    horse.bms = request.bms
    # 脚質区分
    horse.running_style_type = request.running_style_type
    # 現役・引退区分
    horse.status_type = request.status_type
    # メモ
    horse.memo = request.memo


def update_next_race(
    db: Session,
    next_race: NextRace,
    request: NextRaceSaveRequest,
) -> None:
    """
    次走情報更新

    リクエストで受け取った次走情報を
    next_raceテーブルへ更新する。

    Args:
        db: データベースセッション
        next_race: 更新対象の次走情報
        request: 次走情報更新リクエスト
    """

    # リクエストから次走情報を更新
    # レース名
    next_race.race_name = request.race_name
    # 枠順
    next_race.bracket_number = request.bracket_number
    # 馬番
    next_race.horse_number = request.horse_number
    # 斤量
    next_race.weight_carried = request.weight_carried
    # 騎手ID
    next_race.jockey_id = request.jockey_id


def delete_next_race(
    db: Session,
    next_race: NextRace,
) -> None:
    """
    次走情報削除

    指定された次走情報をnext_raceテーブルから削除する。

    Args:
        db: データベースセッション
        next_race: 削除対象の次走情報
    """

    # 次走情報をDBセッションから削除
    db.delete(next_race)

def delete_horse(
    db: Session,
    horse: Horse,
) -> None:
    """
    馬情報削除


    指定された馬情報をhorseテーブルから削除する。
    関連する次走情報・レース回顧情報はDBのON DELETE CASCADEにより削除される。

    Args:
        db: データベースセッション
        horse: 削除対象の馬情報
    """


    # 馬情報をDBセッションから削除
    db.delete(horse)
