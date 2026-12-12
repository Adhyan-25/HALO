"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { randomBytes, randomUUID } = require("node:crypto");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const { PGlite } = require("@electric-sql/pglite");

test("CLI pairing database authorization", async t => {
  const db = new PGlite();
  t.after(() => db.close());
  await db.exec(`
    create role anon;
    create role authenticated;
    create role service_role bypassrls;
    create schema auth;
    create table auth.users (
      id uuid primary key, email_confirmed_at timestamptz, is_anonymous boolean, banned_until timestamptz
    );
  `);
  for (const migration of ["20261208155327_halo_provider_connections.sql", "20261212100000_halo_cli_pair.sql"]) {
    await db.exec(readFileSync(path.join(__dirname, "../supabase/migrations", migration), "utf8"));
  }
  const hash = () => randomBytes(32).toString("hex");
  async function request() {
    const user_id = randomUUID();
    await db.query("insert into auth.users values ($1, now(), false, null)", [user_id]);
    await db.query(`insert into public.halo_provider_connections
      (user_id,provider,nonce,ciphertext,auth_tag,key_version,masked_hint)
      values ($1,'gemini','nonce','encrypted-fixture','tag',1,'1234')`, [user_id]);
    return {user_id, provider:"gemini", model:"fixture", user_hash:hash(), device_hash:hash(),
      client_bucket:hash(), token_hash:hash()};
  }
  async function rpc(op, data) {
    return (await db.query("select public.halo_cli_pair($1,$2) as result", [op, JSON.stringify(data)])).rows[0].result;
  }
  async function authorize(data) {
    assert.equal((await rpc("start", data)).status, "pending");
    assert.deepEqual(await rpc("inspect", data), {status:"ok", provider:data.provider, model:data.model});
    assert.equal((await rpc("approve", data)).status, "approved");
    assert.deepEqual(await rpc("poll", data), {status:"authorized"});
  }
  await t.test("raw records and RPCs are restricted to the intended roles", async () => {
    for (const role of ["anon","authenticated","service_role"]) {
      await db.exec(`set role ${role}`);
      try {
        await assert.rejects(db.exec("select * from public.halo_cli_pairs"), /permission denied/);
        await assert.rejects(db.exec("select public.halo_cli_take_quota('test',1)"), /permission denied/);
        if (role === "service_role") assert.equal((await rpc("start", {})).status, "unavailable");
        else await assert.rejects(rpc("start", {}), /permission denied/);
      } finally { await db.exec("reset role"); }
    }
  });
  await t.test("one exact model can redeem and consume its grant once", async () => {
    const data = await request();
    await authorize(data);
    assert.equal((await rpc("poll", {...data, token_hash:hash()})).status, "expired");
    assert.equal((await rpc("consume", {...data, model:"different"})).status, "unavailable");
    const result = await rpc("consume", data);
    assert.equal(result.status, "ok");
    assert.equal(result.connection.user_id, data.user_id);
    assert.equal(result.connection.nonce, "nonce");
    assert.equal((await rpc("consume", data)).status, "unavailable");
  });
  await t.test("early polling slows down and a different account cannot approve a reviewed code", async () => {
    const data = await request(), other = await request();
    await rpc("start", data);
    assert.equal((await rpc("poll", data)).status, "pending");
    assert.equal((await rpc("poll", data)).status, "slow_down");
    await rpc("inspect", data);
    assert.equal((await rpc("approve", {...data, user_id:other.user_id})).status, "unavailable");
    assert.equal((await rpc("deny", data)).status, "denied");
    assert.equal((await rpc("poll", data)).status, "denied");
  });
  await t.test("rotation, expiry, suspension and deletion each invalidate an authorized grant", async () => {
    for (const mutation of [
      "update public.halo_provider_connections set nonce='rotated' where user_id=$1",
      "update public.halo_cli_pairs set expires_at=now()-interval '1 minute' where user_id=$1",
      "update auth.users set banned_until=now()+interval '1 hour' where id=$1",
      "delete from auth.users where id=$1",
    ]) {
      const data = await request();
      await authorize(data);
      await db.query(mutation, [data.user_id]);
      assert.equal((await rpc("consume", data)).status, "unavailable");
    }
  });
  await t.test("pending requests expire before browser approval", async () => {
    const data = await request();
    await rpc("start", data);
    await db.query("update public.halo_cli_pairs set expires_at=now()-interval '1 minute' where device_hash=$1", [data.device_hash]);
    assert.equal((await rpc("inspect", data)).status, "unavailable");
    assert.equal((await rpc("poll", data)).status, "expired");
  });
});
