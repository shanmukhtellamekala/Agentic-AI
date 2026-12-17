"""Test add_feedback() using real orders from shopease.db."""

from datetime import datetime

from db import init_db, query, transaction
import tools

TEST_EMAIL = "feedback_test@example.com"

BLOCKED = ("processing", "shipped")

INVALID_IDS = [
    "ORD-00000",
    "ORD-99999",
    "not-an-order",
    ""
]


def check(label, actual, expected):
    assert actual == expected, (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def saved_rows(order_id=None):
    sql = "SELECT * FROM feedback WHERE email = ?"
    params = [TEST_EMAIL]

    if order_id is not None:
        sql += " AND order_id = ?"
        params.append(order_id)

    return query(sql, params)


def delete_test_rows():
    with transaction() as conn:
        conn.execute(
            "DELETE FROM feedback WHERE email = ?",
            (TEST_EMAIL,)
        )


def pick_one_order_per_status():
    rows = query(
        "SELECT status, MIN(order_id) AS order_id "
        "FROM orders GROUP BY status ORDER BY status"
    )

    return {
        row["status"]: row["order_id"]
        for row in rows
    }


def test_each_status(orders):

    for status, order_id in orders.items():

        feedback_text = f"Feedback for a {status} order"

        result = tools.add_feedback(
            order_id,
            TEST_EMAIL,
            4,
            feedback_text
        )

        rows = saved_rows(order_id)

        if status in BLOCKED:

            assert "error" in result
            check(
                f"{status} status",
                result["status"],
                status
            )

            assert status in result["error"]
            check(
                f"{status} rows saved",
                len(rows),
                0
            )

            print(
                f"{status:<10} order {order_id}: "
                "rejected, nothing saved"
            )

        else:

            check(
                f"{status} success",
                result.get("success"),
                True
            )

            check(
                f"{status} rows saved",
                len(rows),
                1
            )

            row = rows[0]

            check(
                f"{status} saved fields",
                (
                    row["order_id"],
                    row["email"],
                    row["rating"],
                    row["feedback"]
                ),
                (
                    order_id,
                    TEST_EMAIL,
                    4,
                    feedback_text
                )
            )

            datetime.fromisoformat(row["created_at"])

            print(
                f"{status:<10} order {order_id}: "
                "accepted, row saved"
            )


def test_invalid_orders():

    before = len(saved_rows())

    for bad_id in INVALID_IDS:

        result = tools.add_feedback(
            bad_id,
            TEST_EMAIL,
            5,
            "Invalid order test"
        )

        assert (
            "error" in result
            and "not found" in result["error"]
        ), f"{bad_id!r}: got {result}"

    check(
        "invalid order rows",
        len(saved_rows()),
        before
    )

    print(
        f"invalid order IDs ({len(INVALID_IDS)} tried): "
        "all rejected, nothing saved"
    )


def test_duplicate_feedback(orders):

    order_id = orders["delivered"]

    result = tools.add_feedback(
        order_id,
        TEST_EMAIL,
        3,
        "Duplicate feedback test"
    )

    assert "error" in result
    assert "already" in result["error"].lower()

    print("duplicate feedback: correctly rejected")


def main():

    init_db()

    # Remove old test records before starting
    delete_test_rows()

    orders = pick_one_order_per_status()

    for status in BLOCKED:
        assert status in orders, (
            f"No {status} order found. "
            "Run python generate_data.py first."
        )

    assert "delivered" in orders, (
        "No delivered order found."
    )

    test_each_status(orders)

    test_invalid_orders()

    test_duplicate_feedback(orders)

    print("\nFeedback records saved in database:")
    print("Total:", len(saved_rows()))

    print("\nALL CHECKS PASSED")
    print("Test records have been kept for inspection.")


if __name__ == "__main__":
    main()