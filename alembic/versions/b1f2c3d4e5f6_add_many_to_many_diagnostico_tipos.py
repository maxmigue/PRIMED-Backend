"""Add many-to-many relationship between Diagnostico and TipoCirugia, allow null diagnostico_id

Revision ID: b1f2c3d4e5f6
Revises: a9e10e1d1945
Create Date: 2026-06-04 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b1f2c3d4e5f6'
down_revision: Union[str, None] = 'a9e10e1d1945'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Create the junction table for many-to-many relationship
    op.create_table('Diagnostico_Tipo_Cirugia',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('diagnostico_id', sa.Integer(), nullable=False),
    sa.Column('tipo_cirugia_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['diagnostico_id'], ['Diagnostico.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['tipo_cirugia_id'], ['Tipo_Cirugia.id']),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_Diagnostico_Tipo_Cirugia_id'), 'Diagnostico_Tipo_Cirugia', ['id'], unique=False)
    
    # Migrate existing data from tipo_cirugia_id to the junction table
    op.execute("""
    INSERT INTO "Diagnostico_Tipo_Cirugia" (diagnostico_id, tipo_cirugia_id)
    SELECT id, tipo_cirugia_id FROM "Diagnostico" WHERE tipo_cirugia_id IS NOT NULL
    """)
    
    # Drop the foreign key constraint on tipo_cirugia_id
    op.drop_constraint('Diagnostico_tipo_cirugia_id_fkey', 'Diagnostico', type_='foreignkey')
    
    # Drop the tipo_cirugia_id column from Diagnostico
    op.drop_column('Diagnostico', 'tipo_cirugia_id')
    
    # Update Detalle_Diagnostico to allow NULL diagnostico_id
    op.alter_column('Detalle_Diagnostico', 'diagnostico_id',
               existing_type=sa.Integer(),
               nullable=True)


def downgrade() -> None:
    """Downgrade schema."""
    # Revert Detalle_Diagnostico diagnostico_id back to NOT NULL
    op.alter_column('Detalle_Diagnostico', 'diagnostico_id',
               existing_type=sa.Integer(),
               nullable=False)
    
    # Add back the tipo_cirugia_id column
    op.add_column('Diagnostico', sa.Column('tipo_cirugia_id', sa.Integer(), nullable=True))
    
    # Restore data from junction table
    op.execute("""
    UPDATE "Diagnostico" d
    SET tipo_cirugia_id = (
        SELECT tipo_cirugia_id FROM "Diagnostico_Tipo_Cirugia" dtc
        WHERE dtc.diagnostico_id = d.id
        LIMIT 1
    )
    WHERE EXISTS (
        SELECT 1 FROM "Diagnostico_Tipo_Cirugia" dtc WHERE dtc.diagnostico_id = d.id
    )
    """)
    
    # Add back the foreign key constraint
    op.create_foreign_key('Diagnostico_tipo_cirugia_id_fkey', 'Diagnostico', 'Tipo_Cirugia', ['tipo_cirugia_id'], ['id'])
    
    # Drop the junction table
    op.drop_index(op.f('ix_Diagnostico_Tipo_Cirugia_id'), table_name='Diagnostico_Tipo_Cirugia')
    op.drop_table('Diagnostico_Tipo_Cirugia')
