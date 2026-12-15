import { createRoot } from "react-dom/client";
import MemberList from "./MemberList.tsx";

const domNode = document.getElementById("member_list");
if (domNode) {
  const root = createRoot(domNode);
  root.render(<MemberList />);
} else {
  console.error("Failed to render the member list from React");
}
