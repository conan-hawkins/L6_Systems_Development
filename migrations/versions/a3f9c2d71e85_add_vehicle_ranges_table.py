"""add vehicle_ranges table and rename family columns to range_id

Revision ID: a3f9c2d71e85
Revises: c1b407e443f7
Create Date: 2026-12-03 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a3f9c2d71e85'
down_revision = 'c1b407e443f7'
branch_labels = None
depends_on = None


# The tables whose family column becomes range_id, a foreign key to
# vehicle_ranges.id, with the name of that foreign key.
RANGE_FKS = [
    ("vehicles", "fk_vehicles_range_id_vehicle_ranges"),
    ("vehicle_variants", "fk_vehicle_variants_range_id_vehicle_ranges"),
    ("service_schedules", "fk_service_schedules_range_id_vehicle_ranges"),
]


def upgrade():
    # 1. The new table.
    op.create_table('vehicle_ranges',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('make', sa.String(length=64), nullable=False),
    sa.Column('generation', sa.String(length=32), nullable=False),
    sa.Column('built_from', sa.String(length=7), nullable=False),
    sa.Column('built_before', sa.String(length=7), nullable=False),
    sa.Column('models', sa.JSON(), nullable=False),
    sa.Column('trims', sa.JSON(), nullable=False),
    sa.Column('trim_rules', sa.JSON(), nullable=False),
    sa.Column('options', sa.JSON(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )

    # 2. Rename family to range_id, so the column is named after the table it points at.
    for table, _ in RANGE_FKS:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.alter_column('family', new_column_name='range_id')

    # 3. Existing rows already use range ids such as "vw_golf_mk2", but
    # vehicle_ranges is empty, so the foreign keys below would fail.
    # Add a placeholder range for every id in use. Its build dates are equal,
    # so no car can match it, and the next `flask seed-vehicles` replaces it
    # with the real data. CAST is needed because Postgres won't turn a text
    # literal into JSON on its own inside INSERT ... SELECT.
    op.execute(
        """
        INSERT INTO vehicle_ranges
            (id, make, generation, built_from, built_before, models, trims, trim_rules, options)
        SELECT range_id, range_id, '', '0000-01', '0000-01',
               CAST('[]' AS JSON), CAST('{}' AS JSON), CAST('{}' AS JSON), CAST('{}' AS JSON)
        FROM (
            SELECT range_id FROM vehicles
            UNION SELECT range_id FROM vehicle_variants
            UNION SELECT range_id FROM service_schedules
        ) AS ranges
        """
    )

    # 4. Now every range_id has a matching range, so the foreign keys can be added.
    for table, name in RANGE_FKS:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.create_foreign_key(name, 'vehicle_ranges', ['range_id'], ['id'])


def downgrade():
    # The same steps in reverse.
    for table, name in RANGE_FKS:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_constraint(name, type_='foreignkey')
            batch_op.alter_column('range_id', new_column_name='family')

    op.drop_table('vehicle_ranges')
