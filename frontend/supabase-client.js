
/**
 * LittleCare Supabase Client Initialization
 *
 * Creates one Supabase client for the current browser page
 * and registers it with the authentication module.
 */

import { createClient } from
  'https://esm.sh/@supabase/supabase-js@2';

import { config } from './js/config.js';
import { setSupabaseClient } from './js/auth.js';

// Validate public Supabase configuration.
if (!config.supabase.url || !config.supabase.anonKey) {
  throw new Error(
    'Supabase configuration is missing. ' +
    'Check LITTLECARE_SUPABASE_URL and LITTLECARE_SUPABASE_ANON_KEY.'
  );
}

// Create the Supabase client.
const supabaseClient = createClient(
  config.supabase.url,
  config.supabase.anonKey,
  {
    auth: {
      persistSession: true,
      autoRefreshToken: true,
      detectSessionInUrl: true
    }
  }
);

// Register the client with LittleCare authentication.
setSupabaseClient(supabaseClient);

// Export the initialized client.
export { supabaseClient };
