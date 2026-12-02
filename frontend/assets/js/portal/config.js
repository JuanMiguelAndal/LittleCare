/* Portal configuration. Only PUBLIC values belong here.
   Never put the Supabase service-role key, JWT secret or database URL in frontend files. */
window.LC_CONFIG = {
  API_BASE: 'https://littlecare-7mnn.onrender.com/api/v1', //Use http://127.0.0.1:5000/api/v1 if running the backend locally
  SUPABASE_URL: 'https://rnhfhoeyxennlwfhsbdu.supabase.co',        // https://<project-id>.supabase.co
  SUPABASE_ANON_KEY: 'sb_publishable_8Z8WsSBVk9zYLydtv_cjug_I5ft3zRI',   // public anon key (safe for browsers)
};
