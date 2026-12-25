"""Alembic runs the migrations on the connection that resibo.functions.migrate hands over."""

from alembic import context

from resibo.models import Base

context.configure(connection=context.config.attributes["connection"], target_metadata=Base.metadata)
with context.begin_transaction():
    context.run_migrations()
