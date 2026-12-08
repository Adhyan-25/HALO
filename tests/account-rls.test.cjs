const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { PGlite } = require("@electric-sql/pglite");

test("Postgres enforces profile isolation, immutable ownership, and account deletion", async () => {
  const db = new PGlite();
  try {
    // Minimal Supabase identity surface for an isolated in-memory Postgres instance.
    await db.exec(`
      create role anon;
      create role authenticated;
      create schema auth;
      create table auth.users (id uuid primary key);
      create function auth.jwt() returns jsonb language sql stable
        as $$ select current_setting('request.jwt.claims', true)::jsonb $$;
      create function auth.uid() returns uuid language sql stable
        as $$ select (auth.jwt()->>'sub')::uuid $$;
      grant usage on schema auth to authenticated;
    `);
    const migrations = path.join(__dirname, "..", "supabase", "migrations");
    const migration = fs.readdirSync(migrations).find(name => name.endsWith("_halo_accounts.sql"));
    await db.exec(fs.readFileSync(path.join(migrations, migration), "utf8"));

    const alice = "00000000-0000-4000-8000-000000000001";
    const bob = "00000000-0000-4000-8000-000000000002";
    const charlie = "00000000-0000-4000-8000-000000000003";
    await db.query("insert into auth.users values ($1), ($2), ($3)", [alice, bob, charlie]);
    const identify = (sub, is_anonymous = false) => db.query(
      "select set_config('request.jwt.claims', $1, false)", [JSON.stringify({ sub, is_anonymous })],
    );
    await db.exec("set role authenticated");
    await identify(bob);
    await db.query("insert into public.halo_profiles values ($1, 'Bob')", [bob]);
    await identify(alice);
    const upsert = "insert into public.halo_profiles values ($1, $2) on conflict (user_id) do update set user_id = excluded.user_id, display_name = excluded.display_name";
    await db.query(upsert, [alice, "Alice"]);
    await db.query(upsert, [alice, "New name"]);
    assert.deepEqual((await db.query("select display_name from public.halo_profiles")).rows, [{ display_name: "New name" }]);
    await assert.rejects(db.query(upsert, [bob, "Steal"]), /row-level security/);
    await assert.rejects(db.query(upsert, [charlie, "Forge"]), /row-level security/);
    await assert.rejects(db.query("update public.halo_profiles set user_id = $1", [charlie]), /row-level security/);
    assert.equal((await db.query("update public.halo_profiles set display_name = 'Steal' where user_id = $1", [bob])).affectedRows, 0);
    await assert.rejects(db.query("delete from public.halo_profiles"), /permission denied/);
    await identify(alice, true);
    assert.deepEqual((await db.query("select * from public.halo_profiles")).rows, []);
    await db.exec("reset role; set role anon");
    await assert.rejects(db.query("select * from public.halo_profiles"), /permission denied/);

    await db.exec("reset role");
    await db.query("delete from auth.users where id = $1", [alice]);
    assert.deepEqual((await db.query("select user_id from public.halo_profiles")).rows, [{ user_id: bob }]);
    await db.exec("set role authenticated");
    await identify(alice);
    await assert.rejects(db.query(upsert, [alice, "Stale session"]), /foreign key constraint/);
  } finally {
    await db.close();
  }
});

test("provider key vault has no user-facing table access and cascades with account deletion", async () => {
  const db = new PGlite();
  try {
    await db.exec(`
      create role anon;
      create role authenticated;
      create role service_role bypassrls;
      create schema auth;
      create table auth.users (id uuid primary key);
    `);
    const migrations = path.join(__dirname, "..", "supabase", "migrations");
    const migration = fs.readdirSync(migrations).find(name => name.endsWith("_halo_provider_connections.sql"));
    await db.exec(fs.readFileSync(path.join(migrations, migration), "utf8"));
    const alice = "00000000-0000-4000-8000-000000000001";
    await db.query("insert into auth.users values ($1)", [alice]);
    await db.exec("set role authenticated");
    await assert.rejects(db.query("select * from public.halo_provider_connections"), /permission denied/);
    await assert.rejects(db.query("insert into public.halo_provider_connections(user_id,provider,nonce,ciphertext,auth_tag,key_version,masked_hint) values ($1,'openrouter','n','c','t',1,'1234')", [alice]), /permission denied/);
    await db.exec("reset role; set role anon");
    await assert.rejects(db.query("select * from public.halo_provider_connections"), /permission denied/);
    await db.exec("reset role; set role service_role");
    await db.query("insert into public.halo_provider_connections(user_id,provider,nonce,ciphertext,auth_tag,key_version,masked_hint) values ($1,'openrouter','bm9uY2U=','Y2lwaGVydGV4dA==','dGFn',1,'1234')", [alice]);
    await assert.rejects(db.query("insert into public.halo_provider_connections(user_id,provider,nonce,ciphertext,auth_tag,key_version,masked_hint) values ($1,'openrouter','bm9uY2U=','Y2lwaGVydGV4dA==','dGFn',1,'1234')", [alice]), /duplicate key/);
    await db.exec("reset role");
    await db.query("delete from auth.users where id = $1", [alice]);
    assert.equal((await db.query("select count(*)::int as count from public.halo_provider_connections")).rows[0].count, 0);
  } finally { await db.close(); }
});

test("admin roles and audit are service-only, bootstrap is one-time, and last owner is protected", async () => {
  const db = new PGlite();
  try {
    await db.exec(`
      create role anon;
      create role authenticated;
      create role service_role bypassrls;
      create schema auth;
      create table auth.users (id uuid primary key, email_confirmed_at timestamptz);
    `);
    const migrations = path.join(__dirname, "..", "supabase", "migrations");
    const migration = fs.readdirSync(migrations).find(name => name.endsWith("_halo_admin_roles.sql"));
    await db.exec(fs.readFileSync(path.join(migrations, migration), "utf8"));
    const alice = "00000000-0000-4000-8000-000000000001";
    const bob = "00000000-0000-4000-8000-000000000002";
    await db.query("insert into auth.users values ($1, now()), ($2, now())", [alice, bob]);
    await db.exec("set role authenticated");
    await assert.rejects(db.query("select * from public.halo_user_roles"), /permission denied/);
    await assert.rejects(db.query("select public.halo_bootstrap_first_owner($1)", [alice]), /permission denied/);
    await db.exec("reset role; set role service_role");
    await db.query("select public.halo_bootstrap_first_owner($1)", [alice]);
    await assert.rejects(db.query("select public.halo_bootstrap_first_owner($1)", [bob]), /already configured/);
    await assert.rejects(db.query("select public.halo_revoke_owner($1)", [alice]), /last owner/);
    await db.query("insert into public.halo_user_roles(user_id, role) values ($1, 'owner')", [bob]);
    await db.query("select public.halo_revoke_owner($1)", [alice]);
    assert.deepEqual((await db.query("select user_id, role from public.halo_user_roles")).rows, [{ user_id: bob, role: "owner" }]);
    assert.deepEqual((await db.query("select action from public.halo_admin_audit order by id")).rows,
      [{ action: "owner_bootstrapped" }, { action: "owner_revoked" }]);
  } finally { await db.close(); }
});
