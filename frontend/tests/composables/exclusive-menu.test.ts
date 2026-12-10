import { describe, expect, it } from "vitest";
import { nextTick, ref } from "vue";

import { useExclusiveMenu } from "../../src/composables/exclusive-menu";

describe("exclusive menus", () => {
  it("closes the open menu when another one opens", async () => {
    const language = ref(false);
    const account = ref(false);
    useExclusiveMenu(language);
    useExclusiveMenu(account);
    account.value = true;
    await nextTick();
    language.value = true;
    await nextTick();
    await nextTick();
    expect(language.value).toBe(true);
    expect(account.value).toBe(false);
  });
});
