"use client";
import { useParams } from "next/navigation";
import { allRestaurants, api, Dish } from "@/lib/api";
import { DishCard, Photo, State, useLoad } from "@/components/ui";

export default function Menu() {
  const { id } = useParams<{ id: string }>();
  const { data, error } = useLoad(() => Promise.all([allRestaurants(), api<Dish[]>(`/dishes/?restaurant_id=${id}`)]), [id]);
  if (!data) return <State error={error} />;
  const [restaurants, dishes] = data;
  const restaurant = restaurants.find((r) => r.id === id);
  if (!restaurant) return <State error="Restaurant not found." />;
  return (
    <>
      <section className="card flex flex-wrap items-center gap-5 overflow-hidden !p-0">
        <Photo labels={[restaurant.cuisine]} className="h-40 w-full sm:w-64" />
        <div className="p-4">
          <h1 className="text-3xl font-bold">{restaurant.name}</h1>
          <p>{restaurant.cuisine}, {restaurant.city} · {restaurant.rating} ★ · {restaurant.open_hours}</p>
          {!restaurant.is_open && <p className="font-semibold text-red-700">Closed, not taking orders</p>}
        </div>
      </section>
      <div className="grid3">{dishes.map(({ restaurant_name, ...dish }) => <DishCard key={dish.id} dish={dish} />)}</div>
    </>
  );
}
