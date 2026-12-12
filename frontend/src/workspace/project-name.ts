import { defineCopy } from "../i18n";

const copy = defineCopy({ tr: { demo: "Demo ortamı" }, en: { demo: "Demo environment" } });

/** The name a project is shown under: the demo project reads as the demo environment everywhere. */
export const projectName = (item: { slug: string; name: string }) => (item.slug === "demo" ? copy().demo : item.name);
