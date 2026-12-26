-- Restrict direct API-role access to the internal private schema.
-- SECURITY DEFINER functions owned by postgres continue to run with owner privileges.
REVOKE ALL ON SCHEMA private FROM PUBLIC;
REVOKE ALL ON SCHEMA private FROM anon;
REVOKE ALL ON SCHEMA private FROM authenticated;

GRANT USAGE ON SCHEMA private TO postgres;
