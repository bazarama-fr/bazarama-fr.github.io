
-- BAZARAMA WORLD: global secret spawn locations and server-validated collection.
create table if not exists public.baza_world_secret_spawns (
 id text primary key,
 secret_slug text not null references public.baza_world_secrets(slug) on delete cascade,
 city_name text not null,
 latitude double precision not null check (latitude between -90 and 90),
 longitude double precision not null check (longitude between -180 and 180),
 discovery_radius_m integer not null default 650 check (discovery_radius_m between 100 and 2000),
 active boolean not null default true,
 created_at timestamptz not null default now()
);
create index if not exists baza_world_secret_spawns_active_idx on public.baza_world_secret_spawns(active, secret_slug);
alter table public.baza_world_secret_spawns enable row level security;
drop policy if exists "Authenticated users can read active World secret spawns" on public.baza_world_secret_spawns;
create policy "Authenticated users can read active World secret spawns" on public.baza_world_secret_spawns for select to authenticated using (active = true);
grant select on public.baza_world_secret_spawns to authenticated;
grant select on public.baza_world_secrets to authenticated;

insert into public.baza_world_secrets (slug,title,teaser,rarity,story,clue_data,region_code,status)
values
('flamant-rose','Le flamant rose','Il surveille les villes depuis mardi. Il refuse de donner son nom.','rare',jsonb_build_object('emoji','🦩','description','Il surveille les villes depuis mardi. Il refuse de donner son nom.'),jsonb_build_array('Cherche ce qui est rose mais ne rougit jamais.'),'GLOBAL','active'),
('ovni','Parking OVNI','Un visiteur galactique a payé son stationnement en fromage.','epic',jsonb_build_object('emoji','🛸','description','Un visiteur galactique a payé son stationnement en fromage.'),jsonb_build_array('Regarde vers le ciel, même quand il fait jour.'),'GLOBAL','active'),
('canard-colossal','Le canard colossal','Il est beaucoup trop grand pour cette ville. Et il le sait.','legendary',jsonb_build_object('emoji','🦆','description','Il est beaucoup trop grand pour cette ville. Et il le sait.'),jsonb_build_array('Coin-coin n''est pas son vrai prénom.'),'GLOBAL','active'),
('couronne-clandestine','Couronne clandestine','Une couronne a été aperçue. Le roi nie toute implication.','mythic',jsonb_build_object('emoji','👑','description','Une couronne a été aperçue. Le roi nie toute implication.'),jsonb_build_array('Le pouvoir n''est pas toujours là où on l''attend.'),'GLOBAL','active'),
('pizza-volante','La pizza volante','Une pizza tourne au-dessus de la ville. Personne n''a commandé.','rare',jsonb_build_object('emoji','🍕','description','Une pizza tourne au-dessus de la ville. Personne n''a commandé.'),jsonb_build_array('Elle ne retombe jamais côté garniture.'),'GLOBAL','active'),
('robot-en-pause','Le robot en pause','Il recharge ses batteries. Merci de ne pas lui parler de lundi.','epic',jsonb_build_object('emoji','🤖','description','Il recharge ses batteries. Merci de ne pas lui parler de lundi.'),jsonb_build_array('Il cherche une prise depuis 2084.'),'GLOBAL','active')
on conflict (slug) do update set title=excluded.title,teaser=excluded.teaser,rarity=excluded.rarity,story=excluded.story,clue_data=excluded.clue_data,region_code=excluded.region_code,status='active';

insert into public.baza_world_secret_spawns (id,secret_slug,city_name,latitude,longitude,discovery_radius_m,active)
values
('delle-1','flamant-rose','Delle',47.5051,7.0328,500,true),
('delle-2','ovni','Delle',47.5018,7.0381,500,true),
('delle-3','canard-colossal','Delle',47.4994,7.0257,500,true),
('delle-4','couronne-clandestine','Delle',47.5072,7.0442,500,true),
('delle-5','pizza-volante','Delle',47.5022,7.0294,500,true),
('delle-6','robot-en-pause','Delle',47.504,7.0402,500,true),
('world-paris','flamant-rose','Paris',48.8584,2.2945,650,true),
('world-london','ovni','Londres',51.5072,-0.1276,650,true),
('world-rome','canard-colossal','Rome',41.9028,12.4964,650,true),
('world-barcelona','couronne-clandestine','Barcelone',41.3851,2.1734,650,true),
('world-lisbon','pizza-volante','Lisbonne',38.7223,-9.1393,650,true),
('world-amsterdam','robot-en-pause','Amsterdam',52.3702,4.8952,650,true),
('world-new-york','flamant-rose','New York',40.758,-73.9855,650,true),
('world-miami','ovni','Miami',25.7617,-80.1918,650,true),
('world-toronto','canard-colossal','Toronto',43.6532,-79.3832,650,true),
('world-mexico','couronne-clandestine','Mexico',19.4326,-99.1332,650,true),
('world-rio','pizza-volante','Rio de Janeiro',-22.9068,-43.1729,650,true),
('world-buenos-aires','robot-en-pause','Buenos Aires',-34.6037,-58.3816,650,true),
('world-tokyo','flamant-rose','Tokyo',35.6595,139.7006,650,true),
('world-seoul','ovni','Séoul',37.5665,126.978,650,true),
('world-bangkok','canard-colossal','Bangkok',13.7563,100.5018,650,true),
('world-singapore','couronne-clandestine','Singapour',1.3521,103.8198,650,true),
('world-sydney','pizza-volante','Sydney',-33.8688,151.2093,650,true),
('world-auckland','robot-en-pause','Auckland',-36.8485,174.7633,650,true),
('world-dubai','flamant-rose','Dubaï',25.2048,55.2708,650,true),
('world-istanbul','ovni','Istanbul',41.0082,28.9784,650,true),
('world-delhi','canard-colossal','New Delhi',28.6139,77.209,650,true),
('world-cape-town','couronne-clandestine','Le Cap',-33.9249,18.4241,650,true),
('world-nairobi','pizza-volante','Nairobi',-1.2921,36.8219,650,true),
('world-lagos','robot-en-pause','Lagos',6.5244,3.3792,650,true),
('world-reykjavik','flamant-rose','Reykjavik',64.1466,-21.9426,650,true),
('world-cairo','ovni','Le Caire',30.0444,31.2357,650,true),
('world-marrakech','canard-colossal','Marrakech',31.6295,-7.9811,650,true),
('world-athens','couronne-clandestine','Athènes',37.9838,23.7275,650,true),
('world-hanoi','pizza-volante','Hanoï',21.0278,105.8342,650,true),
('world-manila','robot-en-pause','Manille',14.5995,120.9842,650,true)
on conflict (id) do update set secret_slug=excluded.secret_slug,city_name=excluded.city_name,latitude=excluded.latitude,longitude=excluded.longitude,discovery_radius_m=excluded.discovery_radius_m,active=true;

create or replace function public.baza_world_award_discovery_xp()
returns trigger language plpgsql security definer set search_path = public, pg_temp
as $$
declare v_rarity text; v_award integer;
begin
 select s.rarity into v_rarity from public.baza_world_secret_spawns p join public.baza_world_secrets s on s.slug=p.secret_slug where p.id=new.item_id;
 v_award := case coalesce(v_rarity,'') when 'mythic' then 100 when 'legendary' then 60 when 'epic' then 40 when 'rare' then 25 else 15 end;
 insert into public.baza_world_player_stats(user_id,xp,level,secrets_found,updated_at) values(new.user_id,v_award,1,1,now())
 on conflict(user_id) do update set xp=public.baza_world_player_stats.xp+v_award,secrets_found=public.baza_world_player_stats.secrets_found+1,level=floor((public.baza_world_player_stats.xp+v_award)/250.0)::integer+1,updated_at=now();
 return new;
end;
$$;

revoke all on table public.baza_world_collections from public, anon, authenticated;
grant select on table public.baza_world_collections to authenticated;

create or replace function public.baza_world_collect_secret(p_spawn_id text,p_lat double precision,p_lon double precision,p_accuracy double precision)
returns jsonb language plpgsql security definer set search_path = public, pg_temp
as $$
declare v_user uuid := auth.uid(); v_spawn record; v_distance double precision; v_inserted text;
begin
 if v_user is null then raise exception 'AUTH_REQUIRED' using errcode='28000'; end if;
 if p_spawn_id is null or length(p_spawn_id)>100 then raise exception 'INVALID_SPAWN' using errcode='22023'; end if;
 if p_lat is null or p_lon is null or p_lat not between -90 and 90 or p_lon not between -180 and 180 then raise exception 'INVALID_COORDINATES' using errcode='22023'; end if;
 if p_accuracy is null or p_accuracy<0 or p_accuracy>100 then raise exception 'GPS_ACCURACY_TOO_LOW' using errcode='22023'; end if;
 select p.id,p.latitude,p.longitude,p.discovery_radius_m,p.secret_slug,s.status,s.starts_at,s.ends_at into v_spawn
 from public.baza_world_secret_spawns p join public.baza_world_secrets s on s.slug=p.secret_slug where p.id=p_spawn_id and p.active=true;
 if not found or v_spawn.status<>'active' or (v_spawn.starts_at is not null and v_spawn.starts_at>now()) or (v_spawn.ends_at is not null and v_spawn.ends_at<=now()) then raise exception 'SECRET_UNAVAILABLE' using errcode='P0002'; end if;
 v_distance := 6371000 * 2 * asin(sqrt(power(sin(radians(p_lat-v_spawn.latitude)/2),2)+cos(radians(p_lat))*cos(radians(v_spawn.latitude))*power(sin(radians(p_lon-v_spawn.longitude)/2),2)));
 if v_distance>v_spawn.discovery_radius_m then return jsonb_build_object('ok',false,'code','TOO_FAR','distance_m',round(v_distance),'radius_m',v_spawn.discovery_radius_m); end if;
 if exists(select 1 from public.baza_world_collections c where c.user_id=v_user and c.collected_at>now()-interval '5 seconds') then return jsonb_build_object('ok',false,'code','SLOW_DOWN'); end if;
 insert into public.baza_world_collections(user_id,item_id) values(v_user,v_spawn.id) on conflict(user_id,item_id) do nothing returning item_id into v_inserted;
 if v_inserted is null then return jsonb_build_object('ok',false,'code','ALREADY_COLLECTED'); end if;
 return jsonb_build_object('ok',true,'spawn_id',v_spawn.id,'secret_slug',v_spawn.secret_slug,'distance_m',round(v_distance));
end;
$$;
revoke all on function public.baza_world_collect_secret(text,double precision,double precision,double precision) from public, anon;
grant execute on function public.baza_world_collect_secret(text,double precision,double precision,double precision) to authenticated;
revoke all on function public.baza_world_award_discovery_xp() from public, anon, authenticated;
