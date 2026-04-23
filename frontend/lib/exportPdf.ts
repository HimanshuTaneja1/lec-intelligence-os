import jsPDF from "jspdf";
import { Message } from "@/app/chat/components/ChatWindow";

export function exportChatAsPdf(messages: Message[], sessionId: string) {
  const doc = new jsPDF({ unit: "mm", format: "a4" });
  const pageWidth = doc.internal.pageSize.getWidth();
  const margin = 15;
  const maxWidth = pageWidth - margin * 2;
  let y = 20;

  // Header
  doc.setFontSize(16);
  doc.setFont("helvetica", "bold");
  doc.text("LEC Intelligence OS — Chat Export", margin, y);
  y += 6;

  doc.setFontSize(9);
  doc.setFont("helvetica", "normal");
  doc.setTextColor(120);
  doc.text(`Session: ${sessionId}  |  Exported: ${new Date().toLocaleString("en-GB")}`, margin, y);
  y += 8;

  doc.setDrawColor(200);
  doc.line(margin, y, pageWidth - margin, y);
  y += 6;

  doc.setTextColor(0);

  messages.forEach((msg) => {
    const isUser = msg.role === "user";

    // Role label
    doc.setFontSize(9);
    doc.setFont("helvetica", "bold");
    doc.setTextColor(isUser ? 37 : 22, isUser ? 99 : 163, isUser ? 235 : 74);
    doc.text(isUser ? "YOU" : "LEC AGENT", margin, y);
    y += 5;

    // Plan line
    if (!isUser && msg.meta?.plan) {
      doc.setFont("helvetica", "italic");
      doc.setFontSize(8);
      doc.setTextColor(120);
      const planLines = doc.splitTextToSize(`Plan: ${msg.meta.plan}`, maxWidth);
      doc.text(planLines, margin, y);
      y += planLines.length * 4 + 1;
    }

    // Content
    doc.setFont("helvetica", "normal");
    doc.setFontSize(10);
    doc.setTextColor(30);
    const lines = doc.splitTextToSize(msg.content.replace(/[#*`]/g, ""), maxWidth);
    lines.forEach((line: string) => {
      if (y > 275) { doc.addPage(); y = 20; }
      doc.text(line, margin, y);
      y += 5;
    });

    // Cost
    if (!isUser && msg.meta?.cost) {
      doc.setFontSize(8);
      doc.setTextColor(160);
      doc.text(
        `💰 $${msg.meta.cost.total_cost_usd.toFixed(4)}  ⚡ ${msg.meta.latency_ms.toFixed(0)}ms  🔤 ${msg.meta.cost.total_tokens} tokens`,
        margin, y
      );
      y += 4;
    }

    y += 5;
    if (y > 275) { doc.addPage(); y = 20; }
  });

  doc.save(`lec-chat-${sessionId.slice(0, 8)}.pdf`);
}