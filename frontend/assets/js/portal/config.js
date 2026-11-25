/* Portal configuration. Only PUBLIC values belong here.
   Never put the Supabase service-role key, JWT secret or database URL in frontend files. */
window.LC_CONFIG = {
  API_BASE: 'http://localhost:5000/api/v1',
  SUPABASE_URL: '',        // https://<project-id>.supabase.co
  SUPABASE_ANON_KEY: '',   // public anon key (safe for browsers)
};
