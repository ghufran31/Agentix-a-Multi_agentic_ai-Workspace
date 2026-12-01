import assert from "node:assert/strict"
import test from "node:test"
import { AxiosError } from "axios"
import { createSessionClient } from "../src/lib/axios.js"

function deferred() {
  let resolve, reject
  const promise = new Promise((done, fail) => { resolve = done; reject = fail })
  return { promise, resolve, reject }
}

function response(config, data, status = 200) {
  return { config, data, status, statusText: "", headers: {} }
}

function rejected(config, status) {
  return new AxiosError("Request failed", undefined, config, undefined, response(config, {}, status))
}

function setup() {
  const entries = new Map()
  const client = createSessionClient("", {
    getItem: (key) => entries.get(key) ?? null,
    setItem: (key, value) => entries.set(key, value),
    removeItem: (key) => entries.delete(key),
  })
  client.startSession("old-access", "old-refresh")
  client.api.defaults.adapter = async (config) => {
    if (config.headers.get("Authorization") !== "Bearer new-access") throw rejected(config, 401)
    return response(config, { verified: true })
  }
  return client
}

test("simultaneous 401 responses share one rotation and retry with the new access token", async () => {
  const client = setup()
  let refreshes = 0
  client.publicApi.defaults.adapter = async (config) => {
    refreshes += 1
    assert.equal(JSON.parse(config.data).refresh, "old-refresh")
    return response(config, { access: "new-access", refresh: "new-refresh" })
  }

  const results = await Promise.all([client.api.get("/one"), client.api.get("/two")])
  assert.equal(refreshes, 1)
  assert.deepEqual(results.map(({ data }) => data), [{ verified: true }, { verified: true }])
  assert.equal(client.tokenStorage.getRefresh(), "new-refresh")
})

test("invalid refresh rejects every waiter and clears the session once", async () => {
  const client = setup()
  let invalidations = 0
  let refreshes = 0
  client.onExpired(() => { invalidations += 1 })
  client.publicApi.defaults.adapter = async (config) => {
    refreshes += 1
    throw rejected(config, 401)
  }

  const results = await Promise.allSettled([client.api.get("/one"), client.api.get("/two")])
  assert.equal(refreshes, 1)
  assert.ok(results.every(({ status }) => status === "rejected"))
  assert.equal(invalidations, 1)
  assert.equal(client.tokenStorage.getAccess(), null)
  assert.equal(client.tokenStorage.getRefresh(), null)
})

test("temporary provider failure preserves the refresh token and allows a later retry", async () => {
  const client = setup()
  let fail = true
  client.publicApi.defaults.adapter = async (config) => {
    if (fail) throw rejected(config, 503)
    return response(config, { access: "new-access", refresh: "new-refresh" })
  }

  await assert.rejects(client.api.get("/me"))
  assert.equal(client.tokenStorage.getRefresh(), "old-refresh")
  fail = false
  assert.equal((await client.api.get("/me")).data.verified, true)
})

test("logout immediately clears credentials and revokes the token from a pending rotation", async () => {
  const client = setup()
  const entered = deferred()
  const rotation = deferred()
  let revocation
  client.publicApi.defaults.adapter = async (config) => {
    if (config.url.includes("/refresh/")) {
      entered.resolve()
      return response(config, await rotation.promise)
    }
    revocation = JSON.parse(config.data).refresh
    return response(config, {})
  }

  const request = assert.rejects(client.api.get("/me"), { code: "ERR_CANCELED" })
  await entered.promise
  const logout = client.endSession()
  assert.equal(client.tokenStorage.getAccess(), null)
  rotation.resolve({ access: "new-access", refresh: "new-refresh" })
  await Promise.all([logout, request])
  assert.equal(revocation, "new-refresh")
  assert.equal(client.tokenStorage.getRefresh(), null)
})
