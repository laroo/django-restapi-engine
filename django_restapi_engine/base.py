from django.db.backends.base.base import BaseDatabaseWrapper
from django.db.backends.base.client import BaseDatabaseClient
from django.db.backends.base.creation import BaseDatabaseCreation
from django.db.backends.base.features import BaseDatabaseFeatures
from django.db.backends.base.introspection import BaseDatabaseIntrospection
from django.db.backends.base.operations import BaseDatabaseOperations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor


class Database(object):
    class Error(Exception):
        pass

    class InterfaceError(Error):
        pass

    class DatabaseError(Error):
        pass

    class DataError(DatabaseError):
        pass

    class OperationalError(DatabaseError):
        pass

    class IntegrityError(DatabaseError):
        pass

    class InternalError(DatabaseError):
        pass

    class ProgrammingError(DatabaseError):
        pass

    class NotSupportedError(DatabaseError):
        pass


class Cursor:
    """Django opens a cursor for introspection, for example in makemigrations. It cannot execute SQL."""

    def execute(self, sql, params=None):
        raise Database.NotSupportedError("RestAPI Engine does not support SQL")

    def executemany(self, sql, param_list):
        raise Database.NotSupportedError("RestAPI Engine does not support SQL")

    def close(self):
        pass


class DatabaseCreation(BaseDatabaseCreation):
    """There is no test database: tests use the configured API handler."""

    def create_test_db(self, *args, **kwargs):
        return self.connection.settings_dict["NAME"]

    def clone_test_db(self, *args, **kwargs):
        pass

    def destroy_test_db(self, *args, **kwargs):
        pass

    def serialize_db_to_string(self):
        return "[]"


class DatabaseIntrospection(BaseDatabaseIntrospection):
    def get_table_list(self, cursor):
        return []


class DatabaseFeatures(BaseDatabaseFeatures):
    atomic_transactions = False
    allows_group_by_pk = False
    empty_fetchmany_value = []
    has_bulk_insert = False
    has_select_for_update = False
    has_zoneinfo_database = False
    related_fields_match_type = False
    supports_regex_backreferencing = False
    supports_sequence_reset = False
    update_can_self_select = False
    # If this is False, TestCase flushes the tables of all its databases after each test.
    supports_transactions = True
    uses_custom_query_class = False
    uses_savepoints = False


class DatabaseOperations(BaseDatabaseOperations):
    compiler_module = "django_restapi_engine.compiler"

    def quote_name(self, name):
        if name.startswith('"') and name.endswith('"'):
            return name
        return '"{}"'.format(name)

    def sql_flush(self, *args, **kwargs):
        return []


class DatabaseWrapper(BaseDatabaseWrapper):
    vendor = "restapi"
    display_name = "RestAPI"

    SchemaEditorClass = BaseDatabaseSchemaEditor
    Database = Database

    client_class = BaseDatabaseClient
    creation_class = DatabaseCreation
    features_class = DatabaseFeatures
    introspection_class = DatabaseIntrospection
    ops_class = DatabaseOperations

    def get_connection_params(self):
        pass

    def get_new_connection(self, connection_params):
        # Django connects again if the connection is None.
        return object()

    def init_connection_state(self):
        pass

    # An API has no transactions: atomic() works, but a rollback does not undo API calls.
    def _set_autocommit(self, autocommit):
        pass

    def _commit(self):
        pass

    def _rollback(self):
        pass

    def _close(self):
        pass

    def is_usable(self):
        return True

    def create_cursor(self, name=None):
        return Cursor()
