"""Standalone script to anonymize existing sample names and seed test data in local MariaDB.

NEVER import this module from backend/main.py so production deployments stay untouched.
Run with: uv run python scripts/seed_test_data.py
"""

from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.db import db_cursor, init_db  # noqa: E402

TEST_MARKER = "测试数据"
FULLSCREEN_MARKER = "测试数据-满屏"


def anonymize_existing_records() -> None:
    """Replace real names/orgs in the 7 original sample rows with fictional ones."""
    updates = [
        (25, "张明", "审核员A", "已通知配餐"),
        (27, "李华", "管理中心", "已通知配餐执行"),
        (28, "王强", "管理中心", None),
        (30, "赵敏", "管理中心", None),
        (63, "张明", "管理中心", None),
        (68, "周涛", "管理中心", None),
        (71, "李华", "管理中心", None),
    ]
    with db_cursor(commit=True) as cursor:
        for rec_id, fullname, approver, exec_report in updates:
            if exec_report is not None:
                cursor.execute(
                    """
                    UPDATE `hq_wy_special_records`
                    SET `create_user_fullname` = %s,
                        `approver` = %s,
                        `execute_report` = %s
                    WHERE `id` = %s
                    """,
                    (fullname, approver, exec_report, rec_id),
                )
            else:
                cursor.execute(
                    """
                    UPDATE `hq_wy_special_records`
                    SET `create_user_fullname` = %s,
                        `approver` = %s
                    WHERE `id` = %s
                    """,
                    (fullname, approver, rec_id),
                )


def seed_test_records() -> None:
    """Idempotently insert rich test records and sample configured ext_info rules."""
    with db_cursor(commit=True) as cursor:
        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM `hq_wy_special_records` WHERE `remarks` = %s",
            (TEST_MARKER,),
        )
        if int(cursor.fetchone()["cnt"]) > 0:
            print("Test records already seeded (remarks='测试数据'), skipping duplicate insert.")
            return

        records = [
            # 1. Breakfast recurring (A2, configured)
            {
                "ban_an_id": 3001,
                "room_name": "A2",
                "create_user_fullname": "陈静",
                "dept_name": "一室",
                "apply_date": datetime(2026, 12, 11, 0, 0, 0),
                "approver": "管理中心",
                "status": 2,
                "execute_report": "已通知配餐执行",
                "suggest": "申请A2对象每天早餐加一颗水煮蛋，豆浆不加糖。",
                "create_time": datetime(2026, 12, 11, 9, 15, 0),
                "rules": [
                    ("A2", "加1颗水煮蛋，无糖豆浆", 1, 0, 0, 1, date(2026, 12, 11), None),
                ],
            },
            # 2. Breakfast recurring (B03, unconfigured status=2)
            {
                "ban_an_id": 3002,
                "room_name": "B03",
                "create_user_fullname": "孙磊",
                "dept_name": "二室",
                "apply_date": datetime(2026, 12, 12, 0, 0, 0),
                "approver": "管理中心",
                "status": 2,
                "execute_report": "已通知配餐执行",
                "suggest": "申请B03对象每天早餐喝小米粥，不要油条和炸物。",
                "create_time": datetime(2026, 12, 12, 8, 40, 0),
                "rules": [],
            },
            # 3. Breakfast single 2026-12-15 (C08, unconfigured status=2)
            {
                "ban_an_id": 3003,
                "room_name": "C08",
                "create_user_fullname": "刘洋",
                "dept_name": "三室",
                "apply_date": datetime(2026, 12, 15, 0, 0, 0),
                "approver": "管理中心",
                "status": 2,
                "execute_report": "已通知配餐执行",
                "suggest": "12月15日早餐纯牛奶加热，另加全麦面包两片。",
                "create_time": datetime(2026, 12, 14, 16, 20, 0),
                "rules": [],
            },
            # 4. Lunch single 2026-12-15 (A05, unconfigured status=2)
            {
                "ban_an_id": 3004,
                "room_name": "A05",
                "create_user_fullname": "张明",
                "dept_name": "一室",
                "apply_date": datetime(2026, 12, 15, 0, 0, 0),
                "approver": "管理中心",
                "status": 2,
                "execute_report": "已通知配餐",
                "suggest": "12月15日午餐主食换清汤挂面，多放青菜。",
                "create_time": datetime(2026, 12, 15, 9, 10, 0),
                "rules": [],
            },
            # 5. Lunch range 2026-12-15~16 (A14, configured)
            {
                "ban_an_id": 3005,
                "room_name": "A14",
                "create_user_fullname": "赵敏",
                "dept_name": "三室",
                "apply_date": datetime(2026, 12, 15, 0, 0, 0),
                "approver": "管理中心",
                "status": 2,
                "execute_report": "已通知配餐执行",
                "suggest": "12月15、16日午餐加一份清蒸鱼（去刺）。",
                "create_time": datetime(2026, 12, 14, 15, 30, 0),
                "rules": [
                    ("A14", "加清蒸鱼（去刺）", 0, 1, 0, 0, date(2026, 12, 15), date(2026, 12, 16)),
                ],
            },
            # 6. Lunch single 2026-12-16 (B12, unconfigured status=2)
            {
                "ban_an_id": 3006,
                "room_name": "B12",
                "create_user_fullname": "王强",
                "dept_name": "四室",
                "apply_date": datetime(2026, 12, 16, 0, 0, 0),
                "approver": "管理中心",
                "status": 2,
                "execute_report": "已通知配餐",
                "suggest": "12月16日午餐少油少盐，米饭减半。",
                "create_time": datetime(2026, 12, 15, 11, 5, 0),
                "rules": [],
            },
            # 7. Lunch recurring (D01, configured)
            {
                "ban_an_id": 3007,
                "room_name": "D01",
                "create_user_fullname": "周涛",
                "dept_name": "五室",
                "apply_date": datetime(2026, 12, 10, 0, 0, 0),
                "approver": "管理中心",
                "status": 2,
                "execute_report": "已通知配餐执行",
                "suggest": "每天午餐不要放香菜、葱花和大蒜。",
                "create_time": datetime(2026, 12, 10, 10, 0, 0),
                "rules": [
                    ("D01", "忌香菜、葱花、大蒜", 0, 1, 0, 1, date(2026, 12, 10), None),
                ],
            },
            # 8. Dinner recurring (A15, unconfigured status=2)
            {
                "ban_an_id": 3008,
                "room_name": "A15",
                "create_user_fullname": "李华",
                "dept_name": "六室",
                "apply_date": datetime(2026, 12, 13, 0, 0, 0),
                "approver": "管理中心",
                "status": 2,
                "execute_report": "已通知配餐执行",
                "suggest": "每天晚餐加一小杯无糖酸奶。",
                "create_time": datetime(2026, 12, 13, 14, 20, 0),
                "rules": [],
            },
            # 9. Dinner single 2026-12-15 (B03, unconfigured status=2)
            {
                "ban_an_id": 3009,
                "room_name": "B03",
                "create_user_fullname": "孙磊",
                "dept_name": "二室",
                "apply_date": datetime(2026, 12, 15, 0, 0, 0),
                "approver": "管理中心",
                "status": 2,
                "execute_report": "已通知配餐执行",
                "suggest": "12月15日晚餐主食换软烂汤面，胃不适清淡为主。",
                "create_time": datetime(2026, 12, 15, 14, 45, 0),
                "rules": [],
            },
            # 10. Dinner range 2026-12-15~17 (C15, unconfigured status=2)
            {
                "ban_an_id": 3010,
                "room_name": "C15",
                "create_user_fullname": "陈静",
                "dept_name": "四室",
                "apply_date": datetime(2026, 12, 15, 0, 0, 0),
                "approver": "管理中心",
                "status": 2,
                "execute_report": "已通知配餐执行",
                "suggest": "12月15日至17日晚餐水果换香蕉一根。",
                "create_time": datetime(2026, 12, 15, 13, 10, 0),
                "rules": [],
            },
            # 11. All-meal recurring halal (A05, configured)
            {
                "ban_an_id": 3011,
                "room_name": "A05",
                "create_user_fullname": "张明",
                "dept_name": "一室",
                "apply_date": datetime(2026, 12, 10, 0, 0, 0),
                "approver": "管理中心",
                "status": 2,
                "execute_report": "已通知配餐执行",
                "suggest": "自2026年12月10日起每餐安排清真餐，不吃猪肉。",
                "create_time": datetime(2026, 12, 10, 9, 0, 0),
                "rules": [
                    ("A05", "清真餐（禁猪肉）", 1, 1, 1, 1, date(2026, 12, 10), None),
                ],
            },
            # 12. All-meal recurring diabetic (C12, configured)
            {
                "ban_an_id": 3012,
                "room_name": "C12",
                "create_user_fullname": "刘洋",
                "dept_name": "五室",
                "apply_date": datetime(2026, 12, 11, 0, 0, 0),
                "approver": "管理中心",
                "status": 2,
                "execute_report": "已通知配餐执行",
                "suggest": "自2026年12月11日起每餐安排低糖糖尿病餐，控油控糖。",
                "create_time": datetime(2026, 12, 11, 10, 30, 0),
                "rules": [
                    ("C12", "低糖糖尿病餐（控油控糖）", 1, 1, 1, 1, date(2026, 12, 11), None),
                ],
            },
            # 13. Multi-rule split record (B12, configured into 2 ext_info rules)
            {
                "ban_an_id": 3013,
                "room_name": "B12",
                "create_user_fullname": "王强",
                "dept_name": "四室",
                "apply_date": datetime(2026, 12, 15, 0, 0, 0),
                "approver": "管理中心",
                "status": 2,
                "execute_report": "已通知配餐执行",
                "suggest": "请于12月15日晚餐给对象加一个荷包蛋。\n该对象申请12月15、16日每餐多加绿叶蔬菜。",
                "create_time": datetime(2026, 12, 15, 10, 15, 0),
                "rules": [
                    ("B12", "加1个荷包蛋", 0, 0, 1, 0, date(2026, 12, 15), date(2026, 12, 15)),
                    ("B12", "每餐多加绿叶蔬菜", 1, 1, 1, 0, date(2026, 12, 15), date(2026, 12, 16)),
                ],
            },
            # 14. Pending status=1 (A26, MUST NOT show on big screen)
            {
                "ban_an_id": 3014,
                "room_name": "A26",
                "create_user_fullname": "李华",
                "dept_name": "六室",
                "apply_date": datetime(2026, 12, 16, 0, 0, 0),
                "approver": "管理中心",
                "status": 1,
                "execute_report": "",
                "suggest": "申请12月16日早餐增加一杯温牛奶。",
                "create_time": datetime(2026, 12, 15, 17, 10, 0),
                "rules": [],
            },
            # 15. Pending status=1 (C08, MUST NOT show on big screen)
            {
                "ban_an_id": 3015,
                "room_name": "C08",
                "create_user_fullname": "赵敏",
                "dept_name": "三室",
                "apply_date": datetime(2026, 12, 16, 0, 0, 0),
                "approver": "管理中心",
                "status": 1,
                "execute_report": "",
                "suggest": "申请12月16日午餐加一份番茄鸡蛋汤。",
                "create_time": datetime(2026, 12, 15, 18, 25, 0),
                "rules": [],
            },
        ]

        _insert_records(cursor, records, TEST_MARKER)
        print(f"Seeded {len(records)} test records successfully.")


def _insert_records(cursor, records: list[dict], marker: str) -> None:
    """Insert hq_wy_special_records rows and their optional ext_info rules."""
    for rec in records:
        cursor.execute(
            """
            INSERT INTO `hq_wy_special_records` (
              `ban_an_id`, `suggest`, `room_name`, `create_user_fullname`, `dept_name`,
              `apply_date`, `approver`, `approved_time`, `commit_time`,
              `status`, `type`, `execute_report`, `remarks`,
              `delete_state`, `create_time`, `modify_time`
            ) VALUES (
              %s, %s, %s, %s, %s,
              %s, %s, %s, %s,
              %s, 1, %s, %s,
              0, %s, %s
            )
            """,
            (
                rec["ban_an_id"],
                rec["suggest"],
                rec["room_name"],
                rec["create_user_fullname"],
                rec["dept_name"],
                rec["apply_date"],
                rec["approver"],
                rec["create_time"],
                rec["create_time"],
                rec["status"],
                rec["execute_report"],
                marker,
                rec["create_time"],
                rec["create_time"],
            ),
        )
        record_id = int(cursor.lastrowid)
        for (
            room_name,
            eat_brief,
            mb,
            ml,
            md,
            is_rec,
            start_dt,
            end_dt,
        ) in rec["rules"]:
            cursor.execute(
                """
                INSERT INTO `ext_info` (
                  `record_id`, `room_name`, `eat_brief`,
                  `meal_breakfast`, `meal_lunch`, `meal_dinner`,
                  `is_recurring`, `recur_weekdays`, `start_date`, `end_date`,
                  `is_enabled`, `updated_by`
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, NULL, %s, %s, 1, 'admin')
                """,
                (record_id, room_name, eat_brief, mb, ml, md, is_rec, start_dt, end_dt),
            )


def seed_fullscreen_batch() -> None:
    """Idempotently add ~36 realistic records across A-E zones to fill the entire big screen."""
    with db_cursor(commit=True) as cursor:
        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM `hq_wy_special_records` WHERE `remarks` = %s",
            (FULLSCREEN_MARKER,),
        )
        if int(cursor.fetchone()["cnt"]) > 0:
            print("Fullscreen batch already seeded (remarks='测试数据-满屏'), skipping.")
            return

        # Tuples: (ban_an_id, room, staff, dept, apply_dt, create_dt, suggest, rules)
        # rules: None -> unconfigured status=2; list of (brief, mb, ml, md, is_rec, start_d, end_d)
        specs = [
            # All-meal long-term & multi-day (covers breakfast, lunch, dinner across Dec 15-17)
            (4001, "A1", "张明", "一室", datetime(2026, 12, 10), datetime(2026, 12, 10, 9, 0),
             "自2026年12月10日起每餐全素食，不放葱蒜。",
             [("全素食，忌葱蒜", 1, 1, 1, 1, date(2026, 12, 10), None)]),
            (4002, "A06", "李华", "二室", datetime(2026, 12, 11), datetime(2026, 12, 11, 9, 30),
             "自2026年12月11日起每餐忌海鲜及甲壳类。",
             [("海鲜过敏，禁虾蟹贝类", 1, 1, 1, 1, date(2026, 12, 11), None)]),
            (4003, "A09", "王强", "三室", datetime(2026, 12, 12), datetime(2026, 12, 12, 10, 0),
             "自2026年12月12日起每餐低钠低盐少油。",
             [("低钠少油高血压餐", 1, 1, 1, 1, date(2026, 12, 12), None)]),
            (4004, "A18", "赵敏", "四室", datetime(2026, 12, 12), datetime(2026, 12, 12, 11, 0),
             "自2026年12月12日起每餐主食换软烂面条或粥。",
             [("软食（烂面/稀粥，护牙）", 1, 1, 1, 1, date(2026, 12, 12), None)]),
            (4005, "A24", "周涛", "五室", datetime(2026, 12, 13), datetime(2026, 12, 13, 8, 50),
             "自2026年12月13日起每餐禁辣、禁花椒胡椒。",
             [("完全免辣、免花椒胡椒", 1, 1, 1, 1, date(2026, 12, 13), None)]),
            (4006, "B01", "陈静", "六室", datetime(2026, 12, 10), datetime(2026, 12, 10, 14, 0),
             "自2026年12月10日起每餐禁牛肉羊肉。",
             [("忌牛羊肉", 1, 1, 1, 1, date(2026, 12, 10), None)]),
            (4007, "B07", "孙磊", "七室", datetime(2026, 12, 11), datetime(2026, 12, 11, 15, 0),
             "自2026年12月11日起每餐安排低嘌呤痛风餐，禁内脏浓汤。",
             [("低嘌呤痛风餐（禁内脏/浓汤）", 1, 1, 1, 1, date(2026, 12, 11), None)]),
            (4008, "B14", "刘洋", "八室", datetime(2026, 12, 14), datetime(2026, 12, 14, 9, 10),
             "12月15日至17日每餐减半主食，增加一份烫青菜。",
             [("主食减半 + 加烫青菜", 1, 1, 1, 0, date(2026, 12, 15), date(2026, 12, 17))]),
            (4009, "B22", "黄凯", "一室", datetime(2026, 12, 12), datetime(2026, 12, 12, 16, 20),
             "自2026年12月12日起每餐牛奶改豆浆，乳糖不耐受。",
             [("乳糖不耐受，禁奶制品", 1, 1, 1, 1, date(2026, 12, 12), None)]),
            (4010, "C02", "林雪", "二室", datetime(2026, 12, 13), datetime(2026, 12, 13, 10, 40),
             "自2026年12月13日起每餐加一份去皮鸡胸肉。",
             [("加去皮鸡胸肉一份", 1, 1, 1, 1, date(2026, 12, 13), None)]),
            (4011, "C09", "张明", "三室", datetime(2026, 12, 14), datetime(2026, 12, 14, 11, 15),
             "自2026年12月14日起每餐蔬菜切碎煮软。",
             [("蔬菜切碎煮软（易吞咽）", 1, 1, 1, 1, date(2026, 12, 14), None)]),
            (4012, "C18", "李华", "四室", datetime(2026, 12, 11), datetime(2026, 12, 11, 13, 20),
             "自2026年12月11日起每餐禁花生、核桃等坚果。",
             [("坚果过敏，禁花生核桃", 1, 1, 1, 1, date(2026, 12, 11), None)]),
            (4013, "D02", "王强", "五室", datetime(2026, 12, 13), datetime(2026, 12, 13, 15, 0),
             "12月15日至17日每餐加一份蒸蛋羹。",
             [("加蒸蛋羹一份", 1, 1, 1, 0, date(2026, 12, 15), date(2026, 12, 17))]),
            (4014, "D07", "赵敏", "六室", datetime(2026, 12, 12), datetime(2026, 12, 12, 17, 0),
             "自2026年12月12日起每餐只吃清淡白灼菜，禁油炸。",
             [("纯清淡白灼，禁油炸", 1, 1, 1, 1, date(2026, 12, 12), None)]),
            (4015, "E01", "周涛", "七室", datetime(2026, 12, 10), datetime(2026, 12, 10, 12, 0),
             "自2026年12月10日起每餐安排少数民族清真餐。",
             [("清真餐（独立餐具）", 1, 1, 1, 1, date(2026, 12, 10), None)]),
            (4016, "E06", "陈静", "八室", datetime(2026, 12, 14), datetime(2026, 12, 14, 18, 0),
             "自2026年12月14日起每餐米饭改杂粮饭。",
             [("主食换杂粮饭", 1, 1, 1, 1, date(2026, 12, 14), None)]),

            # Breakfast-focused additions (covers Dec 15-17)
            (4017, "A3", "孙磊", "一室", datetime(2026, 12, 15), datetime(2026, 12, 14, 19, 0),
             "12月15日至17日早餐加一碗热豆花（无糖）。",
             [("加无糖热豆花一碗", 1, 0, 0, 0, date(2026, 12, 15), date(2026, 12, 17))]),
            (4018, "A11", "刘洋", "二室", datetime(2026, 12, 13), datetime(2026, 12, 13, 8, 30),
             "每天早餐配蒸山药两段，鸡蛋改鸭蛋。",
             [("蒸山药2段 + 咸鸭蛋", 1, 0, 0, 1, date(2026, 12, 13), None)]),
            (4019, "A21", "黄凯", "三室", datetime(2026, 12, 14), datetime(2026, 12, 14, 9, 0),
             "每天早餐喝无糖燕麦牛奶粥。",
             None),  # unconfigured status=2
            (4020, "B05", "林雪", "四室", datetime(2026, 12, 15), datetime(2026, 12, 15, 7, 20),
             "12月15日至17日早餐加肉包一个、热豆浆一杯。",
             [("加肉包1个 + 热豆浆", 1, 0, 0, 0, date(2026, 12, 15), date(2026, 12, 17))]),
            (4021, "C05", "张明", "五室", datetime(2026, 12, 14), datetime(2026, 12, 14, 16, 0),
             "每天早餐黑米粥一碗，加煮玉米一根。",
             [("黑米粥 + 煮玉米1根", 1, 0, 0, 1, date(2026, 12, 14), None)]),
            (4022, "D04", "李华", "六室", datetime(2026, 12, 15), datetime(2026, 12, 14, 20, 0),
             "12月15日至17日早餐加鲜肉小馄饨一碗。",
             [("鲜肉小馄饨一碗", 1, 0, 0, 0, date(2026, 12, 15), date(2026, 12, 17))]),
            (4023, "E03", "王强", "七室", datetime(2026, 12, 15), datetime(2026, 12, 15, 7, 10),
             "12月15日至17日早餐蛋花汤不放香菜，加花卷。",
             [("蛋花汤(免香菜) + 花卷", 1, 0, 0, 0, date(2026, 12, 15), date(2026, 12, 17))]),

            # Lunch-focused additions (covers Dec 15-17)
            (4024, "A08", "赵敏", "八室", datetime(2026, 12, 14), datetime(2026, 12, 14, 10, 0),
             "每天午餐加一份清炖排骨汤（少盐）。",
             [("加少盐清炖排骨汤", 0, 1, 0, 1, date(2026, 12, 14), None)]),
            (4025, "A28", "周涛", "一室", datetime(2026, 12, 15), datetime(2026, 12, 15, 9, 40),
             "12月15日至17日午餐主食换荞麦冷面（少醋）。",
             [("主食换荞麦面（少醋）", 0, 1, 0, 0, date(2026, 12, 15), date(2026, 12, 17))]),
            (4026, "B10", "陈静", "二室", datetime(2026, 12, 13), datetime(2026, 12, 13, 11, 20),
             "每天午餐加一份蒜蓉西蓝花。",
             None),  # unconfigured status=2
            (4027, "B16", "孙磊", "三室", datetime(2026, 12, 15), datetime(2026, 12, 15, 9, 50),
             "12月15日至17日午餐加一份番茄牛腩（不辣）。",
             [("加不辣番茄牛腩", 0, 1, 0, 0, date(2026, 12, 15), date(2026, 12, 17))]),
            (4028, "C11", "刘洋", "四室", datetime(2026, 12, 12), datetime(2026, 12, 12, 11, 30),
             "每天午餐额外提供一份去皮苹果切片。",
             [("加去皮苹果切片", 0, 1, 0, 1, date(2026, 12, 12), None)]),
            (4029, "D10", "黄凯", "五室", datetime(2026, 12, 15), datetime(2026, 12, 15, 10, 10),
             "12月15日至17日午餐鱼香肉丝改宫保鸡丁（去花生）。",
             [("加宫保鸡丁（去花生）", 0, 1, 0, 0, date(2026, 12, 15), date(2026, 12, 17))]),
            (4030, "D15", "林雪", "六室", datetime(2026, 12, 14), datetime(2026, 12, 14, 12, 15),
             "每天午餐加一份白灼基围虾（去壳）。",
             [("加去壳白灼虾", 0, 1, 0, 1, date(2026, 12, 14), None)]),

            # Dinner-focused additions (covers Dec 15-17)
            (4031, "A32", "张明", "七室", datetime(2026, 12, 14), datetime(2026, 12, 14, 15, 40),
             "每天晚餐加一碗银耳莲子羹（微甜）。",
             [("加银耳莲子羹（微甜）", 0, 0, 1, 1, date(2026, 12, 14), None)]),
            (4032, "B25", "李华", "八室", datetime(2026, 12, 15), datetime(2026, 12, 15, 14, 20),
             "12月15日至17日晚餐加一份清炒芦笋。",
             [("加清炒芦笋一份", 0, 0, 1, 0, date(2026, 12, 15), date(2026, 12, 17))]),
            (4033, "C14", "王强", "一室", datetime(2026, 12, 13), datetime(2026, 12, 13, 16, 10),
             "每天晚餐主食减半，加玉米一根。",
             None),  # unconfigured status=2
            (4034, "C20", "赵敏", "二室", datetime(2026, 12, 15), datetime(2026, 12, 15, 15, 10),
             "12月15日至17日晚餐加一碗冬瓜丸子汤。",
             [("加冬瓜丸子汤一碗", 0, 0, 1, 0, date(2026, 12, 15), date(2026, 12, 17))]),

            # Multi-item additions on existing rooms (A05, A14, B03)
            (4035, "A05", "周涛", "一室", datetime(2026, 12, 15), datetime(2026, 12, 15, 13, 30),
             "12月15日至17日晚餐另加一盒温热纯牛奶。",
             [("加温热纯牛奶1盒", 0, 0, 1, 0, date(2026, 12, 15), date(2026, 12, 17))]),
            (4036, "A14", "陈静", "三室", datetime(2026, 12, 14), datetime(2026, 12, 14, 17, 10),
             "每天早餐加一杯无糖豆浆和半根玉米。",
             [("加无糖豆浆 + 半根玉米", 1, 0, 0, 1, date(2026, 12, 14), None)]),
        ]

        records: list[dict] = []
        for ban_an_id, room, staff, dept, apply_dt, create_dt, suggest, rule_specs in specs:
            rules = []
            if rule_specs:
                for brief, mb, ml, md, is_rec, start_d, end_d in rule_specs:
                    rules.append((room, brief, mb, ml, md, is_rec, start_d, end_d))
            records.append(
                {
                    "ban_an_id": ban_an_id,
                    "room_name": room,
                    "create_user_fullname": staff,
                    "dept_name": dept,
                    "apply_date": apply_dt,
                    "approver": "管理中心",
                    "status": 2,
                    "execute_report": "已通知配餐执行",
                    "suggest": suggest,
                    "create_time": create_dt,
                    "rules": rules,
                }
            )

        _insert_records(cursor, records, FULLSCREEN_MARKER)
        print(f"Seeded {len(records)} fullscreen test records successfully.")


if __name__ == "__main__":
    init_db()
    anonymize_existing_records()
    seed_test_records()
    seed_fullscreen_batch()
