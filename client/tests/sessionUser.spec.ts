import { beforeEach, describe, expect, it } from "vitest";
import { effectScope } from "vue";
import { useSessionUser } from "../src/composables/useSessionUser";
import { clearSession, saveSession } from "../src/utils/auth";

describe("useSessionUser", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("tracks role changes on login / account switch / logout", () => {
    const scope = effectScope();
    const state = scope.run(() => useSessionUser())!;
    expect(state.isAdmin.value).toBe(false);

    saveSession("tok-admin", { username: "ops01", role: "admin" });
    expect(state.isAdmin.value).toBe(true);

    saveSession("tok-user", { username: "alice01", role: "user" });
    expect(state.user.value?.username).toBe("alice01");
    expect(state.isAdmin.value).toBe(false);

    clearSession();
    expect(state.user.value).toBeNull();
    scope.stop();
  });

  it("stops listening once its scope is disposed", () => {
    const scope = effectScope();
    const state = scope.run(() => useSessionUser())!;
    scope.stop();
    saveSession("tok-admin", { username: "ops01", role: "admin" });
    expect(state.isAdmin.value).toBe(false);
  });
});
