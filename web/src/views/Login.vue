<template>
  <div id="transition-screen" class="fixed inset-0 flex items-center justify-center z-50">
    <div class="fixed inset-0 flex items-center justify-center z-50">
      <Logo customClass="text-azul" />
    </div>
  </div>

  <div
    id="main-content"
    class="flex flex-col lg:flex-row bg-azul text-white p-4 min-h-screen hidden items-center justify-center lg:justify-center"
  >
    <div class="flex flex-col items-center lg:items-start w-full max-w-2xl px-4 pt-10 lg:pt-0">
      <div class="titulo flex justify-center lg:justify-start w-full mt-20 mb-16">
        <Logo />
      </div>
      <div class="slogan text-center lg:text-left mb-24">
        <p class="text-5xl font-bold mb-7 fade-in">Perdeu algo no campus?</p>
        <p class="text-5xl italic font-thin mb-4 fade-in">A gente te ajuda!</p>
      </div>

      <div class="flex justify-center lg:justify-start w-full">
        <button
          ref="animatedButton"
          @click="redirectToLoginMicrosoft"
          class="flex items-center rounded-full bg-gray-50 px-10 py-4 md:px-24 md:py-5 text-azul ring-1 ring-inset ring-gray-500/10 shadow-sm transition transform transition duration-300 hover:scale-105"
        >
          <img
            src="../assets/icons/Microsoft_logo2.svg"
            alt="Logo Microsoft"
            class="h-6 w-auto mr-4"
          />
          <span class="font-bold font-inter text-lg md:text-xl"> Entrar com e-mail da UnB </span>
        </button>
      </div>
    </div>

    <div
      v-if="foundItems.length"
      class="relative flex flex-col items-center w-full max-w-4xl px-4 mt-16 lg:mt-10 lg:ml-10"
      @click="animateButton()"
    >
      <div
        class="grid grid-cols-1 md:grid-cols-2 xxl:grid-cols-3 gap-8 w-full justify-items-center"
      >
        <ItemCard
          v-for="item in foundItemsToDisplay"
          :key="item.id"
          :name="item.name"
          :location="item.location_name"
          :time="formatTime(item.created_at)"
          :image="item.image_urls[0] || NotAvailableImage"
          :id="item.id"
          :disabled="true"
        />
      </div>
      <div
        class="absolute bottom-0 left-0 w-full h-60 bg-gradient-to-t from-azul to-transparent flex justify-center items-end pb-4"
      >
        <button
          class="bg-laranja text-white font-semibold px-16 py-2 rounded-lg shadow-sm transition transform transition duration-300 hover:scale-105"
        >
          Ver Mais
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref, computed, onBeforeUnmount } from "vue";
import Logo from "../components/Logo.vue";
import { fetchFoundItems } from "@/services/apiItems";
import { formatTime } from "@/utils/dateUtils";
import ItemCard from "../components/Item-Card.vue";
import NotAvailableImage from "@/assets/images/not-available.png";

const foundItems = ref([]);
const animatedButton = ref(null);
const windowWidth = ref(window.innerWidth);

function updateWidth() {
  windowWidth.value = window.innerWidth;
}

onMounted(async () => {
  window.addEventListener("resize", updateWidth);

  const transitionScreen = document.getElementById("transition-screen");
  const mainContent = document.getElementById("main-content");

  setTimeout(() => {
    transitionScreen.classList.add("fade-out");
  }, 500);

  transitionScreen.addEventListener("animationend", () => {
    transitionScreen.classList.add("hidden");
    mainContent.classList.remove("hidden");
    mainContent.classList.add("fade-in");
  });

  const response = await fetchFoundItems({
    page: 1,
    search: "",
    category_name: "",
    location_name: "",
  });

  foundItems.value = response.results;
});

onBeforeUnmount(() => {
  window.removeEventListener("resize", updateWidth);
});

const itemsToShow = computed(() => {
  return windowWidth.value >= 1341 ? 6 : 4;
});

const foundItemsToDisplay = computed(() => foundItems.value.slice(0, itemsToShow.value));

function animateButton() {
  if (animatedButton.value) {
    window.scrollTo({ top: 0, behavior: "smooth" });

    let checkScroll = setInterval(() => {
      if (window.scrollY === 0) {
        clearInterval(checkScroll);

        animatedButton.value.classList.add("scale-125");

        setTimeout(() => {
          animatedButton.value.classList.remove("scale-125");
        }, 300);
      }
    }, 50);
  }
}

function redirectToLoginMicrosoft() {
  const apiUrl = import.meta.env.VITE_API_URL || `${window.location.origin}/api`;
  const backendUrl = apiUrl.replace(/\/api\/?$/, "");
  window.location.href = `${backendUrl}/microsoft/login/`;
}
</script>

<style scoped>
.fade-out {
  animation: fadeOut 1s forwards;
}

@keyframes fadeOut {
  0% {
    opacity: 1;
  }
  100% {
    opacity: 0;
  }
}

.fade-in {
  animation: fadeIn 1s forwards;
}

@keyframes fadeIn {
  0% {
    opacity: 0;
  }
  100% {
    opacity: 1;
  }
}
</style>
