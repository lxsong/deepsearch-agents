import "ant-design-vue/dist/reset.css";
import { App as AntApp, ConfigProvider, theme } from "ant-design-vue";
import { createApp, h } from "vue";
import App from "./App.vue";
import "./styles.css";

const themeConfig = {
  algorithm: theme.darkAlgorithm,
  token: {
    colorPrimary: "#20d6ff",
    colorSuccess: "#5dff9f",
    colorWarning: "#ffc857",
    colorError: "#ff5c7a",
    colorInfo: "#7c8cff",
    colorBgBase: "#05070b",
    colorBgContainer: "rgba(12, 18, 28, 0.86)",
    colorBorder: "rgba(113, 247, 255, 0.18)",
    borderRadius: 8,
    fontFamily:
      "'IBM Plex Sans', 'PingFang SC', 'Microsoft YaHei', system-ui, sans-serif",
    fontFamilyCode:
      "'JetBrains Mono', 'SFMono-Regular', Consolas, 'Liberation Mono', monospace"
  },
  components: {
    Button: {
      controlHeightLG: 46,
      primaryShadow: "0 0 24px rgba(32, 214, 255, 0.26)"
    },
    Input: {
      activeBorderColor: "#20d6ff",
      hoverBorderColor: "#5dff9f"
    }
  }
};

createApp({
  render: () =>
    h(
      ConfigProvider,
      { theme: themeConfig },
      {
        default: () =>
          h(AntApp, null, {
            default: () => h(App)
          })
      }
    )
}).mount("#root");
