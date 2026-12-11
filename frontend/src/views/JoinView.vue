<script setup lang="ts">
import { onMounted, ref } from "vue";

import LoadingSkeleton from "../components/shared/LoadingSkeleton.vue";
import { defineCopy } from "../i18n";
import { useSessionStore } from "../stores/session";
import { useWorkspaceStore } from "../stores/workspace";
import { acceptInvitation } from "../workspace/service";
import { takePendingInvitation } from "../workspace/invitation";
import { roleCopy, teamMessage } from "../workspace/team";
import { TelemetryApiError } from "../telemetry/types";

const words = defineCopy({
  tr: { joining: "Davet kabul ediliyor", joined: (name: string, role: string) => `${name} projesine ${role} olarak katıldınız.`, home: "Ana sayfaya dön" },
  en: { joining: "Accepting the invitation", joined: (name: string, role: string) => `You joined ${name} as ${role}.`, home: "Back to home" },
});

const session = useSessionStore();
const workspace = useWorkspaceStore();
const error = ref("");

onMounted(async () => {
  // The router already moved the token from the address into memory.
  const token = takePendingInvitation();
  if (!token) {
    error.value = teamMessage("invitation_not_found");
    return;
  }
  try {
    const result = await session.withFreshAccess((access) => acceptInvitation(access, token));
    const { useToastStore } = await import("../stores/toast");
    useToastStore().flash({ variant: "success", message: words().joined(result.workspace.name, roleCopy().names[result.role]) });
    workspace.select(result.workspace.slug, "/ana-sayfa");
  } catch (failure) {
    error.value = teamMessage(failure instanceof TelemetryApiError ? failure.code : "failed");
  }
});
</script>

<template>
  <section class="join" aria-live="polite">
    <p v-if="error" class="join-error" role="alert">{{ error }}</p>
    <LoadingSkeleton v-else variant="records" :lines="2" :label="words().joining" />
    <RouterLink v-if="error" class="dash-link" to="/ana-sayfa">{{ words().home }} <span class="dash-arrow" aria-hidden="true">→</span></RouterLink>
  </section>
</template>

<style scoped>
.join { display: grid; gap: 14px; max-width: 36rem; }
.join-error { margin: 0; color: var(--color-danger); font-size: 15px; line-height: 1.6; }
</style>
