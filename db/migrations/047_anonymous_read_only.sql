-- PostgREST logs in as the authenticator and switches to the anonymous role.
-- SET ROLE alone does not apply the target role's session defaults.
ALTER ROLE kokusho_authenticator SET default_transaction_read_only = on;
ALTER ROLE kokusho_anon SET default_transaction_read_only = on;

-- PostgREST explicitly starts READ WRITE transactions for mutations and
-- VOLATILE RPCs called via POST. Reject those before the main query runs.
CREATE OR REPLACE FUNCTION api.request_settings() RETURNS void
LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog AS $$
BEGIN
  IF current_user = 'kokusho_anon' AND NOT current_setting('transaction_read_only')::boolean THEN
    RAISE EXCEPTION USING ERRCODE = '25006', MESSAGE = 'Anonymous API access requires a read-only transaction';
  END IF;
  PERFORM set_config('statement_timeout','2s',true);
END $$;

NOTIFY pgrst, 'reload config';
