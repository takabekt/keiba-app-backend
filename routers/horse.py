"""
Keiba API - 馬情報APIルーティング

馬情報検索画面で利用する馬一覧取得API、
指定された馬IDから馬基本情報・次走情報を取得する
馬詳細取得API、および馬情報と次走情報を登録する
馬情報登録APIを提供します。

馬一覧取得APIでは、馬名および次走レース名による
部分一致検索を行います。

馬詳細取得APIでは、馬情報・次走情報・騎手情報を取得し、
フロントエンド向けのレスポンスを生成します。

馬情報登録APIでは、馬情報と任意の次走情報を登録します。
馬情報と次走情報は同一トランザクションで処理し、
データの整合性を担保します。
"""

import logging
from datetime import date

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy.orm import Session

from core.database import get_db
from repositories.horse_repository import (
    create_horse,
    create_next_race,
    delete_horse,
    delete_next_race,
    get_horse_by_id,
    get_horses_with_next_race,
    get_jockey_by_id,
    get_next_race_by_horse_id,
    update_horse,
    update_next_race,
)
from schemas import (
    HorseCreateResponse,
    HorseDetailResponse,
    HorseResponse,
    HorseSaveRequest,
    NextRaceCreateResponse,
    NextRaceDetailResponse,
    SuccessResponse,
)

# このファイル用のLoggerを取得
logger = logging.getLogger(__name__)

# 性別区分変換マップ
SEX_TYPE_MAP = {0: "牡", 1: "牝", 2: "セン"}

# このRouter内のすべてのエンドポイントに
# 「/api/horses」を共通のURLとして付与
router = APIRouter(prefix="/api/horses", tags=["馬"])


def calculate_horse_age(birth_date: date) -> int:
    """
    競馬年齢算出

    競走馬は毎年1月1日に加齢するため、
    現在年 - 生年で年齢を算出する。
    """
    return date.today().year - birth_date.year


# エンドポイント固有の追加パスはないため、
# prefixと組み合わせた最終パスは「GET /api/horses」となる
@router.get("", response_model=list[HorseResponse])
async def get_horses(
    keyword: str | None = Query(
        default=None, max_length=50, description="検索キーワード"
    ),
    db: Session = Depends(get_db),
):
    """
    馬一覧取得API

    検索条件が指定された場合は、
    馬名または次走レース名の部分一致検索を行う。

    検索条件未指定時は全件取得し、
    馬名順で返却する。
    """

    # 馬一覧および次走情報を取得
    horses = get_horses_with_next_race(
        db,
        keyword,
    )

    result = []

    # 馬一覧取得APIレスポンス生成
    for horse, next_race in horses:
        result.append(
            HorseResponse(
                # 馬ID
                id=horse.id,
                # 馬名
                horse_name=horse.name,
                # 性別区分を表示名へ変換
                gender=SEX_TYPE_MAP.get(horse.sex_type, ""),
                # 生年月日から競馬年齢を算出
                age=calculate_horse_age(horse.birth_date),
                # 次走レース名
                # 次走情報が存在しない場合はNone
                next_race_name=(next_race.race_name if next_race else None),
            )
        )

    return result


# 「/{horse_id}」をprefixの後ろに追加するため、
# 最終パスは「GET /api/horses/{horse_id}」となる
@router.get(
    "/{horse_id}",
    response_model=HorseDetailResponse,
)
async def get_horse_detail(
    horse_id: int,
    db: Session = Depends(get_db),
):
    """
    馬詳細取得API

    指定された馬IDをもとに、
    馬情報を取得する。
    """

    # 馬IDによる馬情報取得
    horse = get_horse_by_id(
        db,
        horse_id,
    )

    # 対象馬が存在しない場合
    if horse is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="指定された馬情報が存在しません。",
        )

    # 馬IDによる次走情報取得
    next_race = get_next_race_by_horse_id(
        db,
        horse_id,
    )

    # 騎手情報
    jockey = None

    # 次走情報と騎手IDが存在する場合
    if next_race is not None and next_race.jockey_id is not None:
        jockey = get_jockey_by_id(
            db,
            next_race.jockey_id,
        )

    # 次走情報レスポンス
    next_race_response = None

    # 次走情報が存在する場合
    if next_race is not None:
        next_race_response = NextRaceDetailResponse(
            # 次走情報ID
            id=next_race.id,
            # レース名
            race_name=next_race.race_name,
            # 枠順
            bracket_number=next_race.bracket_number,
            # 馬番
            horse_number=next_race.horse_number,
            # 斤量
            weight_carried=next_race.weight_carried,
            # 騎手ID
            jockey_id=next_race.jockey_id,
            # 騎手名
            # 騎手情報が存在しない場合はNone
            jockey_name=(jockey.jockey_name if jockey is not None else None),
        )
    # 馬詳細取得APIレスポンス生成
    # 編集画面で区分値をそのまま更新データとして利用できるよう、文字列へ変換せず返却
    return HorseDetailResponse(
        # 馬ID（horse.id）
        id=horse.id,
        # 馬名
        horse_name=horse.name,
        # 生年月日
        birth_date=horse.birth_date,
        # 生年月日から競馬年齢を算出
        age=calculate_horse_age(horse.birth_date),
        # 性別区分
        sex_type=horse.sex_type,
        # 血統・父
        sire=horse.sire,
        # 血統・母
        dam=horse.dam,
        # 血統・母父
        bms=horse.bms,
        # 脚質区分
        running_style_type=horse.running_style_type,
        # 現役・引退区分
        status_type=horse.status_type,
        # メモ
        memo=horse.memo,
        # 次走情報
        # 次走情報が存在しない場合はNone
        next_race=next_race_response,
    )


# エンドポイント固有の追加パスはないため、
# prefixと組み合わせた最終パスは「POST /api/horses」となる。
# GETと同じパスだが、HTTPメソッドが異なるため別のAPIとして扱われる。
@router.post(
    "",
    response_model=HorseCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_horse_info(
    request: HorseSaveRequest,
    db: Session = Depends(get_db),
):
    """
    馬情報登録API

    馬情報と任意の次走情報を
    同一トランザクション内で登録する。

    登録処理中にエラーが発生した場合は、
    すべての登録処理をRollbackする。
    """

    try:
        # 馬情報を登録
        horse = create_horse(
            db,
            request,
        )

        # 次走情報登録結果の初期値
        # 次走情報を登録しない場合はNoneのままとする
        next_race = None

        # 次走情報が入力されており、
        # いずれかの項目に値が設定されている場合のみ登録する。
        #
        # 以下の場合は次走情報を登録しない。
        # ・next_raceが未指定
        # ・next_raceがnull
        # ・next_raceが空オブジェクト（{}）
        if (
            # 次走情報が指定されていることを確認
            request.next_race is not None
            # 次走情報内のいずれかの項目が
            # None以外であることを確認
            and any(
                value is not None
                for value in (
                    # レース名
                    request.next_race.race_name,
                    # 枠順
                    request.next_race.bracket_number,
                    # 馬番
                    request.next_race.horse_number,
                    # 斤量
                    request.next_race.weight_carried,
                    # 騎手ID
                    request.next_race.jockey_id,
                )
            )
        ):
            # 登録したhorse.idを次走情報のhorse_idとして設定し、
            # 次走情報登録Repository関数を呼び出す
            next_race = create_next_race(
                # データベースセッション
                db,
                # 登録した馬ID
                horse.id,
                # 次走情報登録リクエスト
                request.next_race,
            )

        # 次走情報レスポンスの初期値
        # 次走情報を登録していない場合はNoneのままとする
        next_race_response = None

        # 次走情報を登録した場合
        if next_race is not None:
            next_race_response = NextRaceCreateResponse(
                # 次走情報ID
                id=next_race.id,
                # レース名
                race_name=next_race.race_name,
                # 枠順
                bracket_number=next_race.bracket_number,
                # 馬番
                horse_number=next_race.horse_number,
                # 斤量
                weight_carried=next_race.weight_carried,
                # 騎手ID
                jockey_id=next_race.jockey_id,
            )

        # 馬情報登録APIレスポンスを生成
        # Commit前にレスポンスを生成し、
        # レスポンス生成でエラーが発生した場合もRollbackの対象とする
        response = HorseCreateResponse(
            # 馬ID
            id=horse.id,
            # 馬名
            horse_name=horse.name,
            # 性別区分
            sex_type=horse.sex_type,
            # 生年月日
            birth_date=horse.birth_date,
            # 血統（父）
            sire=horse.sire,
            # 血統（母）
            dam=horse.dam,
            # 血統（母父）
            bms=horse.bms,
            # 脚質区分
            running_style_type=horse.running_style_type,
            # 現役・引退区分
            status_type=horse.status_type,
            # メモ
            memo=horse.memo,
            # 次走情報
            # 次走情報を登録していない場合はNone
            next_race=next_race_response,
        )

        # horseとnext_raceの登録処理を確定
        # next_raceを登録していない場合はhorseのみ確定する
        db.commit()

        # 登録結果を返却
        return response

    except Exception:
        # 未確定のhorseとnext_raceの登録処理を取り消す
        db.rollback()

        # 例外情報とスタックトレースをログへ出力
        logger.exception("馬情報登録処理でエラーが発生しました。")

        # 例外を再送出し、
        # 既存の共通例外ハンドラーへ処理を引き渡す
        raise


@router.put(
    "/{horse_id}",
    response_model=SuccessResponse,
    status_code=status.HTTP_200_OK,
)
async def update_horse_info(
    horse_id: int,
    request: HorseSaveRequest,
    db: Session = Depends(get_db),
):
    """
    馬情報更新API

    指定された馬IDをもとに、
    馬情報と任意の次走情報を同一トランザクション内で更新する。
    更新処理中にエラーが発生した場合は、すべての更新処理をRollbackする。
    次走情報は以下の条件で更新処理を分岐する。
    1. リクエストの次走情報がnullまたは全項目未入力の場合
    - DBに次走情報が存在する場合は削除する
    - DBに次走情報が存在しない場合は何もしない
    2. リクエストの次走情報に1項目以上の値が設定されている場合
    - DBに次走情報が存在する場合は更新する
    - DBに次走情報が存在しない場合は新規登録する

    Args:
        horse_id: 更新対象の馬ID
        request: 馬情報更新リクエスト
        db: データベースセッション

    Returns:
        更新成功メッセージ
    """

    # 馬IDによる馬情報取得
    horse = get_horse_by_id(
        db,
        horse_id,
    )

    # 対象馬が存在しない場合
    if horse is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="指定された馬情報が存在しません。",
        )

    try:
        # 馬情報を更新
        update_horse(
            db,
            horse,
            request,
        )
        # 馬IDによる次走情報取得
        next_race = get_next_race_by_horse_id(
            db,
            horse_id,
        )
        # リクエストの次走情報がnullの場合
        if (
            request.next_race is None
            # または
            # 次走情報の全項目がNoneの場合
            or not any(
                value is not None
                for value in (
                    # レース名
                    request.next_race.race_name,
                    # 枠順
                    request.next_race.bracket_number,
                    # 馬番
                    request.next_race.horse_number,
                    # 斤量
                    request.next_race.weight_carried,
                    # 騎手ID
                    request.next_race.jockey_id,
                )
            )
        ):
            # 次走情報が存在する場合は削除する
            if next_race is not None:
                delete_next_race(
                    db,
                    next_race,
                )
        else:
            # 次走情報が存在する場合は更新する
            if next_race is not None:
                update_next_race(
                    db,
                    next_race,
                    request.next_race,
                )
            # 次走情報が存在しない場合は新規登録する
            else:
                create_next_race(
                    db,
                    horse_id,
                    request.next_race,
                )
        # 更新成功レスポンスを生成
        response = SuccessResponse(
            message="馬情報を更新しました。",
        )
        # 更新処理を確定
        db.commit()

        # 更新メッセージを返却
        return response

    except Exception:
        # 未確定のhorseとnext_raceの更新処理を取り消す
        db.rollback()

        # 例外情報とスタックトレースをログへ出力
        logger.exception("馬情報更新処理でエラーが発生しました。")

        # 例外を再送出し、
        # 既存の共通例外ハンドラーへ処理を引き渡す
        raise

@router.delete(
    "/{horse_id}",
    response_model=SuccessResponse,
    status_code=status.HTTP_200_OK,
)
async def delete_horse_info(
    horse_id: int,
    db: Session = Depends(get_db),
):
    """
    馬情報削除API

    指定された馬IDをもとに、
    馬情報を同一トランザクション内で削除する。
    削除処理中にエラーが発生した場合は、すべての削除処理をRollbackする。

    Args:
        horse_id: 削除対象の馬ID
        db: データベースセッション

    Returns:
        削除成功メッセージ
    """

    # 馬IDによる馬情報取得
    horse = get_horse_by_id(
        db,
        horse_id,
    )

    # 対象馬が存在しない場合
    if horse is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="指定された馬情報が存在しません。",
        )

    try:
        # 馬情報を削除する
        delete_horse(
            db,
            horse,
        )

        # 削除成功レスポンスを生成
        response = SuccessResponse(
            message="馬情報を削除しました。",
        )

        # 削除処理を確定
        db.commit()

        # 削除メッセージを返却
        return response

    except Exception:
        # 未確定のhorseとnext_raceの削除処理を取り消す
        db.rollback()

        # 例外情報とスタックトレースをログへ出力
        logger.exception("馬情報削除処理でエラーが発生しました。")

        # 例外を再送出し、
        # 既存の共通例外ハンドラーへ処理を引き渡す
        raise
